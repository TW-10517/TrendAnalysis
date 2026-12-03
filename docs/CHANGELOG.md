# Changelog

## 2026-12-03
- T-020 Run survey: collection API over the run controller (create, assisted capture, automatic start/stop, retry, finish, agent import, background analysis) and the screen.
- T-021 Questions: add, reword with reason (new version), minor fix, retire/restore, reorder, tags, CSV export/import.
- T-022 Response explorer: review queues, answer detail with highlighted brands, citations, screenshot, label corrections.
- T-023 Heatmap: AI × question with GALLERIA / own-group toggle; cells open the answers.
- T-024 Citations and Site actions: citation summary (top URLs, types, categories, cited-not-named, new/dropped) and the site to-do list with owner and status.
- Error boundary per screen; code review BUG-031/032 fixed.
- T-019 Overview screen with live data: `GET /api/overview` (KPIs with change vs compare month, by AI, maker-family share, group B rank heatmap, own-domain citations, risk alerts) and the React screen following the mockup. 6 backend + 2 frontend tests.
- T-018 frontend shell from the approved mockup: sidebar (ANALYZE / OPERATE, Next run card), page header, filter bar (month, compare month, AI, question groups) kept in the URL, KPI / chart / table cards with CSV and Excel export, all 11 routes. Sidebar stacks on narrow screens.
- BUG-029 fixed: monthly report rebuilt around the spec's 12 items with tables in PDF and PPTX (heatmap AI × question, reasons, citations, driving sites and next actions, risk quotes, recommended actions with evidence, run log, design proposals, spec-match KPI).
- BUG-030 fixed: full site count and latest observation per URL; spec columns in the responses export. 9 regression tests; suite 188 passed.
- P3-4 code review: verdict FAIL before fixes; 12 findings fixed (BUG-017 to BUG-028) with 24 regression tests; report contents gap logged as BUG-029 (T-017), minor items as BUG-030.
- Merged the two working copies: the 10 P1-P2 code review fixes (BUG-005 to BUG-014, made in the cloud session) applied onto the P4 branch built on the PC. Duplicate T-013 from the cloud session dropped in favour of the PC version.
- .gitattributes: LF in the repository, CRLF for .cmd scripts.
- T-013 corrected to the survey spec (BUG-016): contribution from citing answers, spec action table and priorities, streak of strong/medium months, driving list requires GALLERIA not listed.

## 2026-12-02 (build session 2)
- T-017 monthly PDF / PPTX report: new `backend/reporting.py` assembles the 12-item bundle (cover, exec summary, headline KPIs, month-over-month, by AI, brand share, use-case heatmap, top URLs, citation types, site actions, risks, methodology). `backend/api/reports.py` exposes `GET /api/reports/{id}` for the JSON bundle, `POST /api/reports/{id}/summary/draft` for a numbers-only draft, `PUT /api/reports/{id}/summary` to save an edited summary, and `GET /api/reports/{id}/{pdf|pptx}` for the rendered files. PDF via reportlab, PPTX via python-pptx. Summary is stored in the Setting table (`report:{run_id}:summary`) so it survives between requests but is not append-only.
- 9 new tests in `tests/test_p4_reports.py`. Full suite: 136 passed (was 127).

- T-016 data exports: new `backend/api/exports.py`. `/api/export/{responses,citations,sites}.{csv,xlsx}` and `/api/export/monthly/{run_id}.zip`. CSVs are UTF-8 with BOM and `csv.QUOTE_ALL` so multi-line and Japanese cells open correctly in Excel; XLSX truncates any cell past 32,767 characters with a `…[truncated]` marker (XLSX only, raw CSV keeps the full text). Exports share the T-014 filter dependency and record the active filters in the download filename. The monthly ZIP holds `responses.csv`, `citations.csv`, `sites.csv` plus a README recording collector modes, analyser version and export timestamp.
- 9 new tests in `tests/test_p4_exports.py`. Full suite: 127 passed (was 118).

- T-015 corrections and published snapshots: new `backend/api/overrides.py` (POST/GET /api/overrides, whitelists response_label fields, idempotent replace by natural key + field) and `backend/api/publish.py` (POST /api/runs/{id}/publish → append-only PublishedReport; GET /api/runs/{id}/published, GET /api/published/{id}). Overrides survive re-labelling because `analysis/kpis.dataset` reads them by natural key and applies them on top of whichever AnalysisRun is current. Published snapshots are immutable (append-only listener on PublishedReport) — a later correction creates a new draft via `/api/kpis`, not a mutation. Fixed a latent bug in `backend/api/deps.py` where the shared DB dependency never committed, so every POST was rolled back.
- 9 new tests in `tests/test_p4_corrections.py`. Full suite: 118 passed (was 109).

- T-014 API endpoints and filters (P4 start): new `backend/api/` package. Routers under `/api`: runs, questions, responses, kpis (+ compare, breakdown), citations (top, types), sites (+ driving), settings (brands, unapproved, domains, ai-targets, products). Shared filter schema in `backend/api/filters.py`: months, compare_month, ai, group, question, tag, brand, interpretation, citation_type, site_category, collector_mode, comparable_only. Server binding to 127.0.0.1 is unchanged (`config.HOST`). `comparable_only` is plumbed through but not applied yet; this is noted in TASK_TRACKER and must be implemented before T-014 is VERIFIED.
- 24 new API tests in `tests/test_p4_api.py` (one seeded fixture covering 4 responses across 3 AIs and 3 question groups). Full suite: 109 passed (was 85).
- Re-fixed BUG-003 regression: `scripts/start.cmd` had been simplified to `start "" http://...` before the server was ready; restored the wait-for-/health opener (now always-on inside `backend/__main__.py`, no `--open` flag) and the `.venv` existence check in `start.cmd`.
- BUG-015 (high): katakana brand aliases now match as whole katakana words, so "モデル" is no longer counted as Dell and "フロンティアモデル" is no longer counted as FRONTIER. The "ダイブ" alias for DAIV is removed (ordinary word "dive"); `seed()` reconciles aliases on existing databases at startup.
- Ranked-headings fix: `BrandMatcher.analyse` passes `in_ranked_item=True` to `brands_in` on lines that start with a ranking marker, so bare headings like `2位 FRONTIER` are now counted for brands tagged `needs_pc_context`.
- T-013 cited-site survey: new `analysis/site_survey.py` with URL selection (first-seen + top-20 + previously surveyed), affiliate detection (A8.net, ValueCommerce, Moshimo, Amazon, Rakuten, LinkShare, AccessTrade), PR-label check, operator and last-updated extraction, GALLERIA/competitor listings with ranks and models, site category + contribution + next action/priority tables, consecutive-months count, and append-only persistence into `sites` + `site_observations`. Fetcher is injected so tests use in-memory HTML; a safe default fetcher with a 15s timeout is provided for live use.
- 13 new T-013 tests (`tests/test_p3_sites.py`) + 5 new BUG-015 / ranked-headings cases in `tests/test_p3_brands.py`. Full suite: 85 passed (was 67).

## 2026-12-02 (build session 1)
- T-001: project skeleton (FastAPI backend on 127.0.0.1:8765, React + TypeScript + Vite + Tailwind frontend with the mockup tokens, Windows scripts, README).
- T-002: database schema for every table, append-only rules, seed data (4 AIs, 21 questions, 27 brands, 18 domains).
- T-003: import format with validation, importer, converter for the spec's CSV layouts.
- T-004–T-007: collector with assisted, agent and automatic modes, 4 AI adapters, run controller with resume.
- scripts/tracker.py to update task statuses.
- T-010: local LLM client (Ollama, strict JSON, answers passed as data); default model qwen2.5 on CPU (D-012); scripts/check-model.cmd.
- Fixed BUG-001 in scripts/tracker.py; BUG-002 (model tag); BUG-003 (start.cmd opened the browser before the server was ready).
- T-001 verified on the PC.
- T-008 started: brand matcher and ranking (analysis/brands.py).
- T-009: per-answer labels and the versioned analysis pipeline; fixed BUG-004.
- T-011: KPI engine (Wilson ranges, Fisher test, A/B-only denominators, corrections applied).
- Code Simplifier plugin run on analysis/ (brands, labels, kpis, pipeline, llm); behaviour unchanged.

## 2026-12-02
- Project created. Initial audit and planning: requirements, master plan, architecture, 32 tasks with acceptance criteria, decisions D-001–D-008, risks RISK-001–RISK-010.
- Survey spec copied to docs/reference/survey-spec.md.
