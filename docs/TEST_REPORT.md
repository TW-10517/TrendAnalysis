# Test Report

Record only tests that were actually run.

| Date | Scope | Command | Passed | Failed | Skipped | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-03 | P3-4 review fixes (BUG-017 to BUG-028) | `python -m pytest -q` | 179 | 0 | 0 | 24 regression tests incl. PDF text read back with pypdf (Japanese renders); Code Simplifier pass |
| 2026-12-03 | T-013 spec corrections (BUG-016) | `python -m pytest -q` | 154 | 0 | 0 | Site-survey tests updated to the spec (+3 new); Code Simplifier pass |
| 2026-12-03 | Merge: P1-P2 review fixes (BUG-005 to BUG-014) applied onto P4 | `python -m pytest -q` | 151 | 0 | 0 | 136 tests of the P4 branch + 15 review regression tests, run in the cloud workspace |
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
| 2026-12-03 | BUG-029/030 regression | `python3 -m pytest tests/test_bug029_030.py -q` | 9 | 0 | 0 | every spec item present; heatmap AI × question; month comparison and URL changes; run log counts; spec-match note; ≤3 recommendations with evidence; PDF has Japanese headings and tables; site total and re-survey dedupe; export spec columns |
| 2026-12-03 | Full suite after BUG-029/030 + Code Simplifier | `python3 -m pytest -q` | 188 | 0 | 0 | +9 from 179 |
| 2026-12-03 | T-018 frontend shell | `npx vitest run`; `npx tsc -b`; `npx oxlint src`; Playwright (Chrome) script | 4 | 0 | 0 | nav groups and active page; months newest first and compare list; KPI card baseline/change/range; filter → API and export parameters; screenshots at 1440 and 390 px with 2 imported months, no console errors; AI filter writes ?ai=A4, closes on outside click and Esc |
| 2026-12-03 | T-019 Overview | `python3 -m pytest tests/test_p5_overview.py -q`; `npx vitest run` | 6 + 6 | 0 | 0 | latest month by default and same numbers as /api/kpis; compare month changes; empty database; maker families count once per answer; heatmap best rank and unranked mention; own citations; screen renders KPIs, changes, finding titles, heatmap links, risks expand; empty-state text; Playwright screenshots 1440/390 px, no console errors |
| 2026-12-03 | Full backend suite after T-019 | `python3 -m pytest -q` | 194 | 0 | 0 | +6 from 188 |
| 2026-12-03 | T-020..T-024 backend | `python3 -m pytest tests/test_p5_collect.py tests/test_p5_questions.py tests/test_p5_responses.py tests/test_p5_overview.py tests/test_p5_citations_sites.py -q` | 27 | 0 | 0 | run create/legal gate/capture/override without browser/retry replaces failed/finish/import/analyse; question versions, reasons, minor, retire, reorder, CSV round trip and all-or-nothing; response queues, corrections in list, highlights, screenshot outside runs refused; heatmap cells; citation summary with compare and AI filter; site owner/status/review queue; driving list one row per URL |
| 2026-12-03 | T-020..T-024 frontend | `npx vitest run` | 14 | 0 | 0 | run form (allowed modes, active questions, count), resume and retry; question edit asks reason, retire; highlight never renders HTML, queue tab, correction posts override; heatmap toggle and cell links; citations links; site status saves |
| 2026-12-03 | Screens in Chrome | Playwright script against a server with 2 imported months + 1 surveyed site | 7 screens | 0 | 0 | 1440 px screenshots of Run survey (incl. live create run → record problem), Questions, Response explorer with detail, Heatmap, Citations, Site actions; 390 px Response explorer; no console errors |

## Outstanding failures

| Test | Since | Linked bug |
| --- | --- | --- |
| November import against real files (T-003) | 2026-12-02 | Not a bug: waiting for the November CSV files |
| Adapters against live AI pages (T-006, T-029) | 2026-12-02 | Not a bug: needs the Windows PC and the legal answer |
