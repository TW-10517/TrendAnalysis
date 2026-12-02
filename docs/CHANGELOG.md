# Changelog

## 2026-12-02 (build session 2)
- T-021 Questions screen: POST `/api/questions` (creates version 1 + auto display_order; 409 on duplicate; 422 on bad id or group) and PATCH `/api/questions/{id}` (text change → new QuestionVersion with change_reason required, closes previous valid_to; `minor=True` overwrites in place; retire via `active=false`; tags and display_order patched freely). `frontend/src/pages/Questions.tsx` lists active questions (toggle for retired), group filter, Edit and Create dialogs, and an **Ask** button per row that routes to `/ask?q=...` — the Ask page now reads the `q` query param for its initial text. Reorder + sets + CSV import/export deferred.
- 8 new pytest cases + 5 new vitest cases. Full suite: pytest 150, vitest 27.

- T-033 on-demand "Ask now" (new scope, D-013): `POST /api/ask {question, ais}` dispatches each selected AI through a `LazyBrowserCollector` backed by the existing `collector/browser.BrowserWorker`, runs `analysis.labels.label_answer` (no LLM, no persistence), returns `{status, text, citations, brands, interpretation, galleria_score, own_group_score, own_domain_cited}` per AI. Blocked / login-walled sites report their status and stop — the project rule "never log in / never solve CAPTCHAs" still applies. New `/ask` page in the frontend (OPERATE group): textarea + AI checkboxes + Check button + per-AI result cards (brand chips, highlighted answer text, numbered citations). Monthly survey workflow unchanged. Tests inject a `FakeCollector` through dependency overrides so CI never needs Playwright.
- 6 new pytest cases (`tests/test_p4_ask.py`) + 6 new vitest cases (`frontend/src/test/ask.test.tsx`). Full suite: pytest 142, vitest 22.

- T-019 Overview screen: `frontend/src/pages/Overview.tsx` wired to `/api/kpis`, `/api/kpis/breakdown?by=ai_id` and `/api/citations/top`. 5 KPI cards (mention, first-place, own-group, mention-when-GPU-reading, own-domain citation) with Wilson ranges and n; by-AI breakdown bars for mention and first-place; brand share-of-voice bars (GALLERIA / mouse / others coloured from the design tokens); top-cited URLs table with an `/api/export/citations.csv` download; Dospara citation card (filters the top URLs to `dospara.co.jp`); risk alerts derived locally (no data, n<50, missing AIs, mention rate <30%, `cited_not_named`). `lib/api.ts` is the typed fetch wrapper that reads `FilterState` into URL params; `hooks/useApi.ts` handles loading / error / cancellation; `hooks/useFilters.ts` reads the outlet context from Layout. Heatmap tile is deferred to T-023 (dedicated screen). npm build + oxlint clean; vitest 16 (+ 6 new cases).
- BUG-016 (high) fixed: the T-018 `App.tsx` nested a second `<BrowserRouter>` inside the one in `main.tsx`, so the built shell rendered a blank page. Dropped the inner Router and updated the smoke test to wrap `<App />` in `MemoryRouter`. Caught by running the production bundle in jsdom.
- T-018 frontend shell (P5 start): react-router-dom routing with a shared `<Layout />`, `Sidebar` (ANALYZE / OPERATE groups + Next run card), `Header`, `FilterBar` (month / AI / group / comparable-only; hidden on OPERATE routes), and reusable cards: `Card`, `KpiCard` (value, change, range, n, notable flag), `ChartCard`, `TableCard` (with optional Export button). Design tokens from ARCHITECTURE.md live in `src/index.css` as a Tailwind v4 `@theme` block. One `<Placeholder />` per screen points at the task that will build it.
- 10 vitest cases in `frontend/src/test/shell.test.tsx` + 1 updated smoke; `npm run build` and `oxlint` clean.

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
