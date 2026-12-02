"""Import format (T-003) and importer.

A run folder contains:

    manifest.json        RunManifest
    responses.jsonl      one ResponseRecord per line
    citations.jsonl      one CitationRecord per line (optional)
    calibration.jsonl    one CalibrationRecord per line (optional, imported surveys only)
    screenshots/, html/  files referenced by responses (optional)

Every file is validated before anything is written; an invalid folder imports nothing.
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis.urls import canonicalize, domain_of, registrable_matches

from . import config
from .models import (
    COLLECTOR_MODES,
    STATUS_CODES,
    AITarget,
    CalibrationLabel,
    Citation,
    Domain,
    Question,
    QuestionSetSnapshot,
    QuestionVersion,
    Response,
    Run,
)

FORMAT_VERSION = 1


class RunManifest(BaseModel):
    format_version: int = FORMAT_VERSION
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    label: str = ""
    collector_modes: dict[str, str] = {}
    attempts: dict[str, int] = {}
    ai_timings: dict[str, dict[str, str]] = {}
    browser_version: str = ""
    notes: str = ""

    @field_validator("collector_modes")
    @classmethod
    def _modes(cls, v):
        for ai, mode in v.items():
            if mode not in COLLECTOR_MODES:
                raise ValueError(f"unknown collector mode {mode!r} for {ai}")
        return v


class ResponseRecord(BaseModel):
    key: str = Field(min_length=1)
    ai_id: str
    question_id: str
    question_text: str | None = None
    attempt: int = Field(default=1, ge=1)
    status: str
    status_reason: str = ""
    model_name: str = ""
    web_search: Literal["yes", "no", "unknown"] = "unknown"
    text: str = ""
    screenshot: str = ""
    html: str = ""
    collected_at: datetime | None = None
    collector_mode: str = "import"
    capture_id: str = ""  # ties citations to this capture (review finding 4)

    @field_validator("status")
    @classmethod
    def _status(cls, v):
        if v not in STATUS_CODES:
            raise ValueError(f"unknown status {v!r}")
        return v

    @field_validator("collector_mode")
    @classmethod
    def _mode(cls, v):
        if v not in COLLECTOR_MODES:
            raise ValueError(f"unknown collector mode {v!r}")
        return v


class CitationRecord(BaseModel):
    response_key: str
    position: int = Field(ge=0)
    site_name: str = ""
    url: str = ""
    title: str = ""
    placement: Literal["body", "product_card", "related"] = "body"
    anchor: str = ""
    galleria_nearby: bool | None = None
    special: Literal["", "no_sources", "url_not_shown", "collapsed"] = ""
    collapsed_count: int = 0
    citation_type: str = ""
    capture_id: str = ""


class CalibrationRecord(BaseModel):
    response_key: str
    fields: dict


class ImportError_(Exception):
    """Raised with a list of human-readable problems; nothing was written."""

    def __init__(self, problems: list[str]):
        super().__init__(f"{len(problems)} problem(s): " + "; ".join(problems[:5]))
        self.problems = problems


def _read_jsonl(path: Path, model, problems: list[str]) -> list:
    out = []
    if not path.exists():
        return out
    lines = path.read_text(encoding="utf-8").splitlines()
    last = max((i for i, l in enumerate(lines) if l.strip()), default=-1)
    for n, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            out.append(model.model_validate_json(line))
        except ValidationError as e:
            if n - 1 == last and not line.rstrip().endswith("}"):
                continue  # half-written last line from a crash: ignored, the item is collected again

            for err in e.errors():
                loc = ".".join(str(x) for x in err["loc"])
                problems.append(f"{path.name}:{n} {loc}: {err['msg']}")
    return out


def _dedupe(responses: list) -> list:
    """Keep the last record per key (a repeated capture replaces the earlier one; review finding 1)."""
    by_key = {}
    for r in responses:
        by_key.pop(r.key, None)
        by_key[r.key] = r
    return list(by_key.values())


def _inside(folder: Path, rel: str) -> bool:
    """True if rel stays inside folder on every OS (review finding 6: '/x' and 'C:x' on Windows)."""
    if not rel or "\\" in rel or ":" in rel or rel.startswith(("/", "\\")):
        return False
    try:
        return (Path(folder) / rel).resolve().is_relative_to(Path(folder).resolve())
    except (OSError, ValueError):
        return False


def validate_folder(folder: Path, session: Session):
    folder = Path(folder)
    problems: list[str] = []
    manifest = None
    mpath = folder / "manifest.json"
    if not mpath.exists():
        problems.append("manifest.json is missing")
    else:
        try:
            manifest = RunManifest.model_validate_json(mpath.read_text(encoding="utf-8"))
        except ValidationError as e:
            problems += [f"manifest.json {'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
    if not (folder / "responses.jsonl").exists():
        problems.append("responses.jsonl is missing")
    responses = _dedupe(_read_jsonl(folder / "responses.jsonl", ResponseRecord, problems))
    citations = _read_jsonl(folder / "citations.jsonl", CitationRecord, problems)
    calibration = _read_jsonl(folder / "calibration.jsonl", CalibrationRecord, problems)

    ai_ids = set(session.scalars(select(AITarget.id)))
    current = {}
    for q in session.scalars(select(Question)):
        if q.versions:
            current[q.id] = q.versions[-1]
    keys: set[str] = set()
    combos: set[tuple] = set()
    for r in responses:
        if r.key in keys:
            problems.append(f"responses.jsonl: duplicate key {r.key}")
        keys.add(r.key)
        if r.ai_id not in ai_ids:
            problems.append(f"responses.jsonl {r.key}: unknown AI {r.ai_id}")
        qv = current.get(r.question_id)
        if qv is None:
            problems.append(f"responses.jsonl {r.key}: unknown question {r.question_id}")
        elif r.question_text is not None and r.question_text.strip() != qv.text.strip():
            problems.append(f"responses.jsonl {r.key}: question text differs from {r.question_id} v{qv.version}")
        combo = (r.ai_id, r.question_id, r.attempt)
        if combo in combos:
            problems.append(f"responses.jsonl {r.key}: duplicate AI/question/attempt {combo}")
        combos.add(combo)
        for rel in (r.screenshot, r.html):
            if not rel:
                continue
            if not _inside(folder, rel):
                problems.append(f"responses.jsonl {r.key}: unsafe path {rel}")
            elif not (folder / rel).exists():
                problems.append(f"responses.jsonl {r.key}: file not found {rel}")
    captures = {r.key: r.capture_id for r in responses}
    citations = [c for c in citations if c.response_key not in captures or c.capture_id == captures[c.response_key]]
    for c in citations:
        if c.response_key not in keys:
            problems.append(f"citations.jsonl: unknown response_key {c.response_key}")
    for c in calibration:
        if c.response_key not in keys:
            problems.append(f"calibration.jsonl: unknown response_key {c.response_key}")
    if problems:
        raise ImportError_(problems)
    return manifest, responses, citations, calibration, current


def _citation_type(session: Session, domain: str, cache: dict) -> str:
    if not cache:
        cache.update({d.domain: d.citation_type for d in session.scalars(select(Domain))})
    for known, ctype in cache.items():
        if registrable_matches(domain, known):
            return ctype
    return ""


def import_run(folder: Path, session: Session, runs_dir: Path | None = None, run: Run | None = None) -> Run:
    """Validate and import a run folder in one transaction.

    Without `run`, a new run is created and files are copied into the data folder (imports).
    With `run`, the folder is that run's own collect folder: files stay where they are."""
    folder = Path(folder)
    manifest, responses, citations, calibration, current = validate_folder(folder, session)
    copy_files = run is None
    if run is None:
        run = Run(month=manifest.month, label=manifest.label or f"Import {manifest.month}", status="imported",
                  collector_modes=manifest.collector_modes, attempts=manifest.attempts, notes=manifest.notes)
        session.add(run)
    run.ai_timings = manifest.ai_timings
    session.flush()
    used_versions = sorted({current[r.question_id].id for r in responses})
    session.add(QuestionSetSnapshot(run_id=run.id, question_version_ids=used_versions))

    dest = Path(runs_dir or config.RUNS_DIR) / str(run.id)
    by_key: dict[str, Response] = {}
    for r in responses:
        shot = html = ""
        for rel, kind in ((r.screenshot, "shot"), (r.html, "html")):
            if rel:
                target = dest / rel if copy_files else folder / rel
                if copy_files:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(folder / rel, target)
                if kind == "shot":
                    shot = str(target)
                else:
                    html = str(target)
        resp = Response(
            run_id=run.id,
            ai_id=r.ai_id,
            question_version_id=current[r.question_id].id,
            attempt=r.attempt,
            status=r.status,
            status_reason=r.status_reason,
            model_name=r.model_name,
            web_search=r.web_search,
            text=r.text,
            screenshot_path=shot,
            html_path=html,
            collector_mode=r.collector_mode if r.collector_mode != "import" else manifest.collector_modes.get(r.ai_id, "import"),
            **({"collected_at": r.collected_at} if r.collected_at else {}),
        )
        session.add(resp)
        by_key[r.key] = resp
    session.flush()
    cache: dict = {}
    for c in citations:
        canon = canonicalize(c.url) if c.url else ""
        dom = domain_of(canon) if canon else ""
        session.add(
            Citation(
                response_id=by_key[c.response_key].id,
                position=c.position,
                site_name=c.site_name,
                url_raw=c.url,
                url_canonical=canon,
                title=c.title,
                domain=dom,
                placement=c.placement,
                anchor=c.anchor,
                galleria_nearby=c.galleria_nearby,
                citation_type=c.citation_type or (_citation_type(session, dom, cache) if dom else ""),
                special=c.special,
                collapsed_count=c.collapsed_count,
            )
        )
    for cal in calibration:
        session.add(CalibrationLabel(response_id=by_key[cal.response_key].id, fields=cal.fields))
    session.flush()
    return run


def write_folder(folder: Path, manifest: RunManifest, responses: list[ResponseRecord],
                 citations: list[CitationRecord] = (), calibration: list[CalibrationRecord] = ()) -> None:
    """Write records in the import format (used by every collector)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    for name, rows in (("responses.jsonl", responses), ("citations.jsonl", citations), ("calibration.jsonl", calibration)):
        with open(folder / name, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(row.model_dump_json() + "\n")


def append_record(folder: Path, name: str, record: BaseModel) -> None:
    """Append one record and flush it to disk (collectors save after every answer)."""
    with open(Path(folder) / name, "a", encoding="utf-8") as f:
        f.write(record.model_dump_json() + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_lines(path: Path) -> list[dict]:
    """Parsed JSONL lines, skipping a half-written line left by a crash (review finding 2)."""
    out = []
    if not Path(path).exists():
        return out
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def load_keys(folder: Path) -> set[str]:
    return {r["key"] for r in read_lines(Path(folder) / "responses.jsonl") if "key" in r}
