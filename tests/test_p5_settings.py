"""T-028: Settings screen write endpoints (brand / domain / AI target / misc)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(tmp_path / "s.sqlite3"))


# --- Brands -----------------------------------------------------------------

def test_create_brand_adds_it_to_the_dictionary(client):
    r = client.post(
        "/api/settings/brands?name=ACME",
        json={"aliases": ["ACME", "acme"], "group": "competitor_gpu", "color": "#ABCDEF"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "ACME"
    # Shows up in the list
    names = [b["name"] for b in client.get("/api/settings/brands").json()]
    assert "ACME" in names


def test_create_brand_rejects_duplicates(client):
    assert client.post("/api/settings/brands?name=ACME", json={}).status_code == 201
    assert client.post("/api/settings/brands?name=ACME", json={}).status_code == 409


def test_patch_brand_approves_an_unknown_one_and_changes_aliases(client):
    # Pretend an unknown brand was added by the analyzer
    client.post("/api/settings/brands?name=Mystery", json={"approved": False})
    assert {b["name"] for b in client.get("/api/settings/brands/unapproved").json()} == {"Mystery"}

    r = client.patch(
        "/api/settings/brands/Mystery",
        json={"approved": True, "aliases": ["Mystery", "ミステリー"]},
    )
    assert r.status_code == 200
    assert r.json()["approved"] is True
    assert r.json()["aliases"] == ["Mystery", "ミステリー"]
    assert client.get("/api/settings/brands/unapproved").json() == []


def test_patch_brand_unknown_404(client):
    assert client.patch("/api/settings/brands/Nope", json={"approved": True}).status_code == 404


# --- Domains ----------------------------------------------------------------

def test_put_domain_upserts(client):
    r = client.put(
        "/api/settings/domains/www.example.com",
        json={"citation_type": "third_party", "site_category": "major_media", "operator": "Example Co."},
    )
    assert r.status_code == 200
    assert r.json()["site_category"] == "major_media"

    # Update in place
    r2 = client.put(
        "/api/settings/domains/www.example.com",
        json={"site_category": "blog"},
    )
    assert r2.json()["site_category"] == "blog"
    assert r2.json()["citation_type"] == "third_party"  # preserved


# --- AI targets -------------------------------------------------------------

def test_patch_ai_target_changes_allowed_modes(client):
    r = client.patch("/api/settings/ai-targets/A1", json={"allowed_modes": ["assisted", "automatic"]})
    assert r.status_code == 200
    assert set(r.json()["allowed_modes"]) == {"assisted", "automatic"}


def test_patch_ai_target_rejects_unknown_mode(client):
    assert client.patch("/api/settings/ai-targets/A1",
                        json={"allowed_modes": ["lunar"]}).status_code == 422


def test_patch_ai_target_rejects_empty(client):
    assert client.patch("/api/settings/ai-targets/A1",
                        json={"allowed_modes": []}).status_code == 422


def test_patch_ai_target_unknown_id_404(client):
    assert client.patch("/api/settings/ai-targets/Z9",
                        json={"allowed_modes": ["assisted"]}).status_code == 404


# --- Misc settings ----------------------------------------------------------

def test_put_setting_upserts(client):
    r = client.put("/api/settings/llm.model", json={"value": {"name": "qwen2.5:7b"}})
    assert r.status_code == 200
    assert client.get("/api/settings/").json()["llm.model"] == {"name": "qwen2.5:7b"}

    # Replace
    r2 = client.put("/api/settings/llm.model", json={"value": {"name": "qwen2.5:3b"}})
    assert r2.json()["value"] == {"name": "qwen2.5:3b"}
