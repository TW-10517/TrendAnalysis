# Test Report

Record only tests that were actually run.

| Date | Scope | Command | Passed | Failed | Skipped | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-02 | P1 backend (T-001–T-003) | `python -m pytest -q` | 18 | 0 | 0 | Run in the development workspace (Linux, Python 3.13), not yet on the Windows PC |
| 2026-12-02 | P1 frontend (T-001) | `npx vitest run`; `npm run build`; `npx oxlint` | 1 | 0 | 0 | Build and lint clean |
| 2026-12-02 | T-008 brands | `python -m pytest -q` | 51 (cumulative) | 0 | 0 | Japanese snippet cases for brand matching and ranking |
| 2026-12-02 | T-011 KPIs + Code Simplifier pass on analysis/ | `python -m pytest -q` | 67 (cumulative) | 0 | 0 | First run: 1 failure from a wrong reference value in the test; corrected to SciPy's 0.070729. All 67 pass again after simplification |
| 2026-12-02 | T-009 labels and pipeline | `python -m pytest -q` | 60 (cumulative) | 0 | 0 | First run: 2 failures, 1 real bug (BUG-004) and 1 wrong test expectation; both fixed |
| 2026-12-02 | App start on the PC (BUG-003 fix) | `scripts\start.cmd` | 1 | 0 | 0 | Dashboard placeholder opens at http://127.0.0.1:8765 |
| 2026-12-02 | Model check on the PC after BUG-002 fix | `scripts\check-model.cmd` | 1 | 0 | 0 | qwen2.5:7b answered in JSON (user report; answer time not recorded) |
| 2026-12-02 | All backend tests on the Windows PC | `scripts\test.cmd` | 37 | 0 | 0 | Evidence: .pytest_cache on the PC lists 37 tests and no failures; frontend test output not seen |
| 2026-12-02 | T-010 on the PC | `scripts\check-model.cmd` | 0 | 1 | 0 | Setup ran; Ollama reachable; 4 models listed; /api/chat returned 404 (BUG-002) |
| 2026-12-02 | T-010 fix | `python -m pytest -q` | 37 (cumulative) | 0 | 0 | BUG-002 fix tested with a mocked Ollama |
| 2026-12-02 | T-010 LLM client | `python -m pytest -q` | 35 (cumulative) | 0 | 0 | Ollama mocked; real model check pending on the PC (scripts\check-model.cmd) |
| 2026-12-02 | P2 collection (T-004–T-007) | `python -m pytest -q` | 31 (cumulative) | 0 | 0 | Adapters tested on synthetic saved pages; browser replaced by a fake. Real sites untested (T-029) |
| 2026-12-02 (s2) | Baseline re-run after BUG-003 regression fix | `.venv\Scripts\python -m pytest -q` | 67 | 0 | 0 | Confirms the `start.cmd` / `__main__.py` tweak did not break anything |
| 2026-12-02 (s2) | BUG-015 + ranked-headings cases | `.venv\Scripts\python -m pytest tests/test_p3_brands.py -q` | 19 (cumulative) | 0 | 0 | 5 new parametrised cases: katakana whole-word (モデル/Dell, フロンティアモデル/FRONTIER, デル standalone, ダイブ dropped) and `2位 FRONTIER` ranked heading |
| 2026-12-02 (s2) | T-013 site survey | `.venv\Scripts\python -m pytest tests/test_p3_sites.py -q` | 13 | 0 | 0 | Affiliate detection (7 networks), operator/date extraction, listings with rank, affiliate-page contribution, next-action table, failed-fetch path, end-to-end URL selection + SiteObservation persistence |
| 2026-12-02 (s2) | Full suite after T-013 | `.venv\Scripts\python -m pytest -q` | 85 | 0 | 0 | +18 from 67 baseline (5 brand cases + 13 site tests) |
| 2026-12-02 (s2) | T-014 API endpoints | `.venv\Scripts\python -m pytest tests/test_p4_api.py -q` | 24 | 0 | 0 | /api/runs, /api/questions, /api/responses with every filter (ai, group, question, brand, interpretation, months), /api/citations/{top,types}, /api/kpis + /api/kpis/compare error path, /api/sites + /api/sites/driving, /api/settings/{brands,domains,ai-targets}, 127.0.0.1 binding |
| 2026-12-02 (s2) | Full suite after T-014 | `.venv\Scripts\python -m pytest -q` | 109 | 0 | 0 | +24 from 85 |
| 2026-12-02 (s2) | T-015 corrections and published snapshots | `.venv\Scripts\python -m pytest tests/test_p4_corrections.py -q` | 9 | 0 | 0 | create/list overrides, field whitelist, unknown-response rejection, idempotent replace, survival across a new AnalysisRun, publish freezes a snapshot a later override cannot mutate, missing-analysis-run 400, missing-run 404 |
| 2026-12-02 (s2) | Full suite after T-015 | `.venv\Scripts\python -m pytest -q` | 118 | 0 | 0 | +9 from 109 |
| 2026-12-02 (s2) | T-016 CSV/XLSX/ZIP exports | `.venv\Scripts\python -m pytest tests/test_p4_exports.py -q` | 9 | 0 | 0 | UTF-8 BOM + QUOTE_ALL CSV with multi-line + 日本語 + embedded quotes; CSV/XLSX for every table; XLSX 32,767-char truncation; filter plumbing + filter tags in filename; monthly ZIP with README recording model + collector modes; 404 on unknown run |
| 2026-12-02 (s2) | Full suite after T-016 | `.venv\Scripts\python -m pytest -q` | 127 | 0 | 0 | +9 from 118 |
| 2026-12-02 (s2) | T-017 PDF / PPTX reports | `.venv\Scripts\python -m pytest tests/test_p4_reports.py -q` | 9 | 0 | 0 | 12-item bundle, draft summary from numbers only, summary PUT round-trip, PDF magic + filename, PPTX re-opens through python-pptx with 12 slides + is a valid OOXML zip, edited summary reaches both renders, 404 on unknown run |
| 2026-12-02 (s2) | Full suite after T-017 | `.venv\Scripts\python -m pytest -q` | 136 | 0 | 0 | +9 from 127 |
| 2026-12-02 (s2) | T-018 frontend shell | `npx vitest run` | 10 | 0 | 0 | Sidebar ANALYZE/OPERATE groups + Next run card, every nav link present, header reflects the active route, filter bar shows on analysis routes and hides on OPERATE routes, comparable-only toggle, KpiCard/TableCard/ChartCard rendering + Export button |
| 2026-12-02 (s2) | T-018 build + lint | `npm run build`; `npx oxlint` | — | 0 | 0 | tsc + vite build pass; oxlint clean |
| 2026-12-02 (s2) | BUG-016 Router nesting | `node --input-type=module` → jsdom execute `dist/assets/index-*.js` | 1 | 0 | 0 | Pre-fix: "You cannot render a <Router> inside another <Router>" and empty `#root`. Post-fix: root contains 5202 chars with ANALYZE and Overview rendered |
| 2026-12-02 (s2) | T-019 Overview | `npx vitest run` | 16 | 0 | 0 | +6 new cases: 5 KPI cards + n total, by-AI breakdown + brand share, Dospara block + top-URLs table, risk alerts (low n / missing AI / cited-not-named), no-data alert, 500 error state |
| 2026-12-02 (s2) | T-019 build + lint | `npm run build`; `npx oxlint` | — | 0 | 0 | tsc + vite build pass; 2 useApi style warnings (set-state-in-effect, exhaustive-deps) — accepted for standard async-fetch pattern |
| 2026-12-02 (s2) | T-033 backend /api/ask | `.venv\Scripts\python -m pytest tests/test_p4_ask.py -q` | 6 | 0 | 0 | Fake collector via `app.dependency_overrides[get_collector]`; one-AI happy path labels GALLERIA, fan-out to A1/A3/A4, blocked_captcha surfaced, adapter exceptions → error status, unknown AI → 400, empty payload → 422 |
| 2026-12-02 (s2) | T-033 full backend suite | `.venv\Scripts\python -m pytest -q` | 142 | 0 | 0 | +6 from 136 |
| 2026-12-02 (s2) | T-033 frontend | `npx vitest run` | 22 | 0 | 0 | +6 ask cases: render shell, Check POSTs /api/ask + renders GALLERIA / FRONTIER / dospara, toggles reach payload, blocked_captcha surfaced, 500 → error card, Check disabled with no AI |
| 2026-12-02 (s2) | T-021 questions backend | `.venv\Scripts\python -m pytest tests/test_p5_questions.py -q` | 8 | 0 | 0 | Seed loads 21 questions, group filter, create (201) + duplicate 409 + invalid id/group 422, PATCH text requires change_reason, bumps version + closes previous valid_to, minor fix updates in place, retire + tags, unknown id 404 |
| 2026-12-02 (s2) | T-021 full backend suite | `.venv\Scripts\python -m pytest -q` | 150 | 0 | 0 | +8 from 142 |
| 2026-12-02 (s2) | T-021 frontend | `npx vitest run` | 27 | 0 | 0 | +5 questions cases: list hides retired until toggled, group filter reaches query, Ask button prefills /ask?q=..., Edit dialog Save disabled until change_reason or minor, Create dialog posts {id, group, text} |
| 2026-12-02 (s2) | T-028 settings backend | `.venv\Scripts\python -m pytest tests/test_p5_settings.py -q` | 10 | 0 | 0 | brand create 201 + 409 duplicate, approve unknown brand + alias edit, PATCH unknown brand 404, domain PUT upserts and preserves fields, AI target PATCH changes allowed_modes, unknown mode 422, empty modes 422, unknown AI 404, misc setting PUT upserts |
| 2026-12-02 (s2) | T-028 full backend suite | `.venv\Scripts\python -m pytest -q` | 160 | 0 | 0 | +10 from 150 |
| 2026-12-02 (s2) | T-028 frontend | `npx vitest run` | 33 | 0 | 0 | +6 settings cases: Brands tab + unapproved review strip, Approve PATCH hits /brands/{name}, inline alias edit enables Save + PATCHes new list, AI target mode checkbox toggle PATCHes allowed_modes, Domains tab lists seeds, Local model PUT /settings/llm.model |
| 2026-12-02 (s2) | T-020 runs backend | `.venv\Scripts\python -m pytest tests/test_p5_runs.py -q` | 16 | 0 | 0 | create 201 / 422 unknown mode / 400 controller ValueError / bad month, start + 409 already-running, stop, assisted open returns next item, assisted capture with status override, assisted capture 400 on empty queue, finish returns progress, progress merges DB response counts with live controller state, progress 404 on unknown run, import-agent 404 / missing folder 400 / invalid bundle 400 |
| 2026-12-02 (s2) | T-020 full backend suite | `.venv\Scripts\python -m pytest -q` | 176 | 0 | 0 | +16 from 160 |
| 2026-12-02 (s2) | T-020 frontend | `npx vitest run` | 39 | 0 | 0 | +6 runsurvey cases: lists runs + auto-selects first + shows 5/21 progress, current-item banner from /progress, Start posts /api/runs/7/start, Capture POSTs assisted/capture with selected AI, New-run dialog posts month + modes + question_ids, Agent-import dialog sends folder path |
| 2026-12-03 (s3) | T-022 responses backend | `.venv\Scripts\python -m pytest tests/test_p5_responses.py -q` | 9 | 0 | 0 | status=not_shown filter, needs_review filter, status composes with shared ai filter, no-filter returns all 3, screenshot served from RUNS_DIR as image/png, 404 when no screenshot captured, 404 on unknown response, 404 when stored path escapes RUNS_DIR, /api/overrides round-trip replaces by natural_key + field |
| 2026-12-03 (s3) | T-022 full backend suite | `.venv\Scripts\python -m pytest -q` | 185 | 0 | 0 | +9 from 176 |
| 2026-12-03 (s3) | T-022 frontend | `npx vitest run` | 46 | 0 | 0 | +7 responses cases: lists + auto-selects first for detail (brands highlight in text), Not-shown tab reaches ?status=not_shown, Needs-review tab reaches ?needs_review=true, interpretation Save POSTs /api/overrides with response:{id} natural_key, Save enables only on change, screenshot img src is /api/responses/{id}/screenshot, raw HTML never injected via innerHTML (the `<script>` from a mocked answer renders as literal text) |
| 2026-12-03 (s3) | T-024 citations/sites backend | `.venv\Scripts\python -m pytest tests/test_p5_citations_sites.py -q` | 6 | 0 | 0 | /citations/diff lists new + dropped with counts, diff empty when same month, diff handles unknown month (returns only the other side), /sites sorted by priority, /sites/driving returns strong+medium, site-review override round-trip |
| 2026-12-03 (s3) | T-024 full backend suite | `.venv\Scripts\python -m pytest -q` | 191 | 0 | 0 | +6 from 185 |
| 2026-12-03 (s3) | T-024 frontend | `npx vitest run` | 52 | 0 | 0 | +6 citations_sites cases: Citations top URLs + types + cited-not-named, Compare-month input + hint, Sites list sorted by priority, existing reviewed overrides mark rows, Mark-reviewed POST body, Only-unreviewed filter |
| 2026-12-03 (s3) | T-025 compare frontend | `npx vitest run` | 58 | 0 | 0 | +6 compare cases: no fetch until both months set + are different, KPI diff table renders values + marks notable rows (Fisher p<0.05) only, method-change banner from differing collector_modes, missing-AI markers (A3 base-only + A4 compare-only), AI movers sorted by absolute change, new / dropped URLs |

## Outstanding failures

| Test | Since | Linked bug |
| --- | --- | --- |
| November import against real files (T-003) | 2026-12-02 | Not a bug: waiting for the November CSV files |
| Adapters against live AI pages (T-006, T-029) | 2026-12-02 | Not a bug: needs the Windows PC and the legal answer |
