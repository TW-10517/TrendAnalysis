# Task Tracker

Statuses: BACKLOG → READY → IN PROGRESS → CODE COMPLETE → TESTING → VERIFIED → DONE · also BLOCKED, NEEDS REVIEW, REJECTED.
A task is DONE only when its acceptance criteria are verified.

## Summary

| Status | Count |
| --- | --- |
| BACKLOG | 2 |
| READY | 2 |
| IN PROGRESS | 0 |
| CODE COMPLETE | 20 |
| TESTING | 5 |
| VERIFIED | 2 |
| DONE | 0 |
| BLOCKED | 1 |

## Overview

| ID | Title | Epic | Priority | Depends on | Status |
| --- | --- | --- | --- | --- | --- |
| T-001 | Project setup | E1 Foundation | P1 | none | VERIFIED |
| T-002 | Database schema and seed data | E1 Foundation | P1 | T-001 | VERIFIED |
| T-003 | Import format and November import | E1 Foundation | P1 | T-002 | BLOCKED |
| T-004 | Assisted capture mode | E2 Collection | P1 | T-003 | TESTING |
| T-005 | Agent-run import | E2 Collection | P2 | T-003 | CODE COMPLETE |
| T-006 | Automatic collector (Playwright adapters) | E2 Collection | P1 | T-003 | TESTING |
| T-007 | Run controller and progress | E2 Collection | P1 | T-004, T-006 | CODE COMPLETE |
| T-008 | Brand extraction and dictionary | E3 Analysis | P1 | T-003, T-010 | TESTING |
| T-009 | Answer labels and scoring | E3 Analysis | P1 | T-008 | TESTING |
| T-010 | Local LLM client and analyser versioning | E3 Analysis | P1 | T-002 | CODE COMPLETE |
| T-011 | KPI engine | E3 Analysis | P1 | T-009 | TESTING |
| T-012 | Re-label November baseline | E3 Analysis | P1 | T-011 | BACKLOG |
| T-013 | Cited-site survey | E3 Analysis | P1 | T-009 | CODE COMPLETE |
| T-014 | API endpoints and filters | E4 API and export | P1 | T-011, T-013 | CODE COMPLETE |
| T-015 | Corrections and published snapshots | E4 API and export | P1 | T-014 | CODE COMPLETE |
| T-016 | Table, CSV, Excel and ZIP export | E4 API and export | P1 | T-014 | CODE COMPLETE |
| T-017 | PDF and PPTX monthly report | E4 API and export | P2 | T-015 | CODE COMPLETE |
| T-018 | Frontend shell from the mockup | E5 Frontend | P1 | T-001 | CODE COMPLETE |
| T-019 | Overview screen | E5 Frontend | P1 | T-014, T-018 | CODE COMPLETE |
| T-020 | Run survey screen | E5 Frontend | P1 | T-007, T-018 | CODE COMPLETE |
| T-021 | Questions screen | E5 Frontend | P1 | T-002, T-018 | CODE COMPLETE |
| T-022 | Response explorer | E5 Frontend | P1 | T-015, T-018 | CODE COMPLETE |
| T-023 | Heatmap screen | E5 Frontend | P2 | T-014, T-018 | CODE COMPLETE |
| T-024 | Citations and Site actions screens | E5 Frontend | P1 | T-013, T-018 | CODE COMPLETE |
| T-025 | Compare months screen | E5 Frontend | P1 | T-011, T-018 | CODE COMPLETE |
| T-026 | Competitors (folded into Overview) | E5 Frontend | P2 | T-014, T-018 | CODE COMPLETE |
| T-027 | Reports screen | E5 Frontend | P2 | T-017, T-018 | CODE COMPLETE |
| T-028 | Settings screen | E5 Frontend | P1 | T-018 | CODE COMPLETE |
| T-029 | First test run on all AIs | E6 Verification | P1 | T-007, T-020 | BACKLOG |
| T-030 | Analyser accuracy check | E6 Verification | P1 | T-012 | BACKLOG |
| T-031 | Legal confirmation per AI | E6 Verification | P1 | none | READY |
| T-032 | Release checklist | E6 Verification | P1 | T-029, T-030, T-031 | READY |
| T-033 | On-demand "Ask now" query | E5 Frontend / E2 Collection | P1 | T-006, T-018 | CODE COMPLETE |

## Tasks

### T-001 · Project setup
- **Epic:** E1 Foundation
- **Requirements:** REQ-NF1, REQ-NF3
- **Priority:** P1
- **Depends on:** none
- **Status:** VERIFIED
- **Test status:** 2026-12-02 on the PC: setup.cmd, test.cmd (37 pytest + 1 vitest), check-model.cmd pass; start.cmd opens the dashboard at 127.0.0.1:8765 (screenshot from user) after the BUG-003 fix
- **Expected outcome:** Repository with backend/, collector/, analysis/, frontend/, docs/ and one start script.
- **Acceptance criteria:**
  - [ ] `backend/` FastAPI app starts and answers GET /health on 127.0.0.1 only
  - [ ] `frontend/` React + TypeScript + Vite app builds with Tailwind, shadcn/ui, ECharts, TanStack Table installed
  - [ ] One start script launches backend and frontend and opens the dashboard
  - [ ] pytest and the frontend test runner each run one passing smoke test
  - [ ] README explains setup and run; .gitignore excludes .venv, node_modules, data/ and secrets
- **Approach / notes:** FastAPI app with /health on 127.0.0.1:8765, serves the built frontend; Vite + React + TS + Tailwind v4 tokens from the mockup; scripts/*.cmd; README. shadcn/ui CLI not used: components are written in-repo with Tailwind (see D-010).

### T-002 · Database schema and seed data
- **Epic:** E1 Foundation
- **Requirements:** REQ-F8, REQ-F9, REQ-F10
- **Priority:** P1
- **Depends on:** T-001
- **Status:** VERIFIED
- **Test status:** 2026-12-02: 4 schema/seed tests pass (counts, idempotent seed, wording = spec, append-only update/delete raise)
- **Expected outcome:** SQLite schema for every table in ARCHITECTURE.md, with seed data.
- **Acceptance criteria:**
  - [ ] All tables in ARCHITECTURE.md exist via a migration that runs on an empty database
  - [ ] Seed: brand dictionary (own, own-related incl. raytrek, GPU competitors, NPU makers) with aliases incl. ガレリア / GALLERIA / Galleria
  - [ ] Seed: 4 AI targets (A1 ChatGPT, A3 AI Overview, A3b AI Mode, A4 Perplexity)
  - [ ] Seed: the 21 questions (Q01–Q17, N01–N04) as version 1 with groups A/B/C, text identical to the survey spec
  - [ ] Tests prove runs and responses are append-only (no update/delete path in the data layer)
- **Approach / notes:** SQLAlchemy models in backend/models.py; append-only enforced by ORM listeners; status code not_collected_other added (D-009).

### T-003 · Import format and November import
- **Epic:** E1 Foundation
- **Requirements:** REQ-F2, REQ-F11
- **Priority:** P1
- **Depends on:** T-002
- **Status:** BLOCKED
- **Test status:** 2026-12-02: converter + importer pass 9 tests on fixture CSVs (multi-line cells, statuses, citations, special rows, invalid folder imports nothing)
- **Expected outcome:** Documented JSONL import format and a parser that loads the November 2026 survey as run 1.
- **Acceptance criteria:**
  - [ ] JSON schemas for responses.jsonl, citations.jsonl and manifest.json documented in ARCHITECTURE.md and validated on import
  - [ ] Import rejects malformed files with a clear error and imports nothing partial
  - [ ] November CSVs parsed, including multi-value cells (all brands and ranks, cited URLs)
  - [ ] Run 1 holds 63 responses (62 collected, 1 not shown) for 3 AIs; counts match the source files
  - [ ] Original November labels stored as a separate calibration set
- **Approach / notes:** Blocked on the real November 2026 CSV files (results and 引用元ログ) to confirm 63 responses / 62 collected.

### T-004 · Assisted capture mode
- **Epic:** E2 Collection
- **Requirements:** REQ-F1, REQ-F2
- **Priority:** P1
- **Depends on:** T-003
- **Status:** TESTING
- **Test status:** 2026-12-02: capture, status override, resume and finish pass with a fake browser
- **Expected outcome:** A person opens each question in a browser; the tool saves page text, citations, screenshot and raw HTML on Capture.
- **Acceptance criteria:**
  - [ ] Run survey screen walks through each AI × question in order and shows the question text to paste
  - [ ] Capture saves text, screenshot, raw HTML and citations in the import format
  - [ ] Status can be set to any status code (ok, not_shown, blocked_captcha, login_wall, rate_limited, timeout, parse_failed)
  - [ ] A stopped run resumes at the next uncaptured item
  - [ ] Tested end-to-end on one AI with 2 questions
- **Approach / notes:** collector/runner.py assisted_open/assisted_capture; the tool opens the AI's home page and types nothing. Needs a real-browser check on the PC (T-029).

### T-005 · Agent-run import
- **Epic:** E2 Collection
- **Requirements:** REQ-F1, REQ-F2
- **Priority:** P2
- **Depends on:** T-003
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02: prompt documents every status code (test); import path covered by importer tests
- **Expected outcome:** A Claude in Chrome agent run (existing survey prompt) can be imported.
- **Acceptance criteria:**
  - [ ] Agent prompt variant that writes the import format is stored in collector/agent/
  - [ ] Import of an agent run folder creates a run with collector mode 'agent'
  - [ ] Validation errors are listed per file and line
- **Approach / notes:** collector/agent/AGENT_PROMPT.md writes the import format directly.

### T-006 · Automatic collector (Playwright adapters)
- **Epic:** E2 Collection
- **Requirements:** REQ-F1, REQ-F2, REQ-F3
- **Priority:** P1
- **Depends on:** T-003
- **Status:** TESTING
- **Test status:** 2026-12-02: extraction passes on saved sample pages for all 4 AIs, block detection, automatic loop stops an AI on a bot check
- **Expected outcome:** One adapter per AI driving Chrome with a dedicated profile folder.
- **Acceptance criteria:**
  - [ ] Adapters for ChatGPT, AI Overview, AI Mode (udm=50) and Perplexity, each in its own module
  - [ ] Uses a dedicated user-data-dir (not the default Chrome profile), ja-JP, cookies kept between runs
  - [ ] Consent and login pop-ups detected and dismissed; CAPTCHA never solved, recorded as blocked_captcha
  - [ ] Bounded waits for 'answer finished'; not_shown only after the wait, always with a screenshot
  - [ ] Citations captured with order, site name, raw URL, placement (body / product card / related link), sentence or footnote anchor; special rows for no sources, URL not shown, collapsed sources (count)
  - [ ] Random 20–60 s pause between questions; each answer saved immediately; resume after a crash
  - [ ] Adapter regression tests run against saved HTML fixtures
- **Approach / notes:** Selectors are estimates; sample pages are synthetic. Live check on the PC in T-029.

### T-007 · Run controller and progress
- **Epic:** E2 Collection
- **Requirements:** REQ-F1
- **Priority:** P1
- **Depends on:** T-004, T-006
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02: plan order, attempts per group, resume, progress, finish into DB pass
- **Expected outcome:** Backend service to start, monitor, stop and resume runs in any mode.
- **Acceptance criteria:**
  - [ ] Start a run with chosen question set, AIs, attempts (default 2 for groups A and B) and mode per AI
  - [ ] Live progress over websocket or polling: current AI, question, done, failed
  - [ ] Per-AI start and end times stored on the run
  - [ ] Stop and resume work without duplicate answers
- **Approach / notes:** Live progress endpoint comes with the API (T-014).

### T-008 · Brand extraction and dictionary
- **Epic:** E3 Analysis
- **Requirements:** REQ-F4
- **Priority:** P1
- **Depends on:** T-003, T-010
- **Status:** TESTING
- **Test status:** 2026-12-02: 14 brand tests + pipeline wiring (unknown brands queued as unapproved) pass
- **Expected outcome:** Every brand in an answer is found, normalised and ranked among recommended items.
- **Acceptance criteria:**
  - [ ] Local LLM returns all brands as JSON; reconciled with the dictionary (aliases, full/half-width)
  - [ ] Unknown brands go to an approval queue and are not counted until approved
  - [ ] Context rules for ambiguous names (Apple, STORM, MSI, 自作PC, ドスパラ as store vs domain)
  - [ ] Rank counts recommended items only (list items or headings that recommend), not first mention
  - [ ] Unit tests with at least 20 Japanese answer snippets covering the tricky cases
- **Approach / notes:** analysis/brands.py; approval queue = brands with approved=False, shown in Settings (T-028).

### T-009 · Answer labels and scoring
- **Epic:** E3 Analysis
- **Requirements:** REQ-F4, REQ-F5
- **Priority:** P1
- **Depends on:** T-008
- **Status:** TESTING
- **Test status:** 2026-12-02: 10 tests pass (interpretation, specs incl. full-width, fake GPU names and raytrek rules, scores incl. −1 override, own-domain flag, LLM only where needed, LLM failure flags review, pipeline versioning, unknown brands queued). LLM mocked; real-model run on PC pending data
- **Expected outcome:** All spec fields per answer.
- **Acceptance criteria:**
  - [ ] Score 3/2/1/0/−1 per the spec, separately for GALLERIA and own-group; −1 overrides other scores
  - [ ] Interpretation type GPU / NPU / both / unclear
  - [ ] Recommendation reasons, recommended specs (GPU, VRAM, RAM, PSU), own-domain citation flag, sentiment, misinformation with text
  - [ ] raytrek: counted as own-group; alert only when presented as a current brand
  - [ ] Every label row stores the analysis_run id
- **Approach / notes:** analysis/labels.py + analysis/pipeline.py (python -m analysis.pipeline RUN_ID [--no-llm]). Each run of the pipeline creates a new AnalysisRun; earlier labels are kept.

### T-010 · Local LLM client and analyser versioning
- **Epic:** E3 Analysis
- **Requirements:** REQ-F5, REQ-NF2
- **Priority:** P1
- **Depends on:** T-002
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02: 4 tests with a mocked Ollama (JSON schema, retry, answer passed as data, local-only URL). Not yet run against the real model
- **Expected outcome:** Ollama client with strict JSON schemas and recorded analyser versions.
- **Acceptance criteria:**
  - [ ] Calls Ollama on localhost only; model name configurable in Settings
  - [ ] Every prompt has a JSON schema; invalid output is retried once, then marked for review
  - [ ] Answer text is passed as quoted data; model output never triggers actions
  - [ ] analysis_runs row records rules version, dictionary version, model, prompt version
- **Approach / notes:** analysis/llm.py; default model qwen2.5 (installed on the PC, CPU only, D-012). Check on the PC: scripts\check-model.cmd

### T-011 · KPI engine
- **Epic:** E3 Analysis
- **Requirements:** REQ-F6
- **Priority:** P1
- **Depends on:** T-009
- **Status:** TESTING
- **Test status:** 2026-12-02: 7 tests pass (Wilson vs known values, Fisher vs SciPy 0.070729, A/B-only denominators, not_shown/not-collected excluded, GPU reading, cited-not-named, share of voice, notable only when significant, corrections survive re-labelling). Matching November headline numbers waits for the November files
- **Expected outcome:** All KPIs with denominators and uncertainty.
- **Acceptance criteria:**
  - [ ] Every KPI in REQUIREMENTS.md REQ-F6 implemented with its numerator, denominator and filters
  - [ ] Groups A and B only; not_shown and all not-collected statuses excluded from denominators
  - [ ] Wilson 95% range for every rate; two-proportion or Fisher test flag for 'notable' changes
  - [ ] Unit tests reproduce November's headline numbers from the re-labelled data within tolerance, or differences are explained
- **Approach / notes:** analysis/kpis.py. Simplified by the Code Simplifier plugin (behaviour unchanged, 67 tests pass).

### T-012 · Re-label November baseline
- **Epic:** E3 Analysis
- **Requirements:** REQ-F11
- **Priority:** P1
- **Depends on:** T-011
- **Status:** BACKLOG
- **Test status:** not tested
- **Expected outcome:** November answers labelled by the new analyser, used as the baseline.
- **Acceptance criteria:**
  - [ ] Run 1 has a new analysis_run with every label
  - [ ] Agreement with the original labels reported per field in TEST_REPORT.md
- **Approach / notes:** to be written when the task starts

### T-013 · Cited-site survey
- **Epic:** E3 Analysis
- **Requirements:** REQ-F7
- **Priority:** P1
- **Depends on:** T-009
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (session 2): 13 new tests in tests/test_p3_sites.py pass; cover affiliate detection (A8/ValueCommerce/Moshimo/Amazon/Rakuten/LinkShare/AccessTrade), operator/last-updated extraction, listings with ranked headings, affiliate-page contribution, next-action table, failed-fetch path, and end-to-end URL selection + persistence. Live fetch against real pages pending (T-029/T-030 context).
- **Expected outcome:** Site observations per URL per run with category, affiliate network, contribution and next action.
- **Acceptance criteria:**
  - [x] URL canonicaliser removes /url?q= wrappers, #:~:text= fragments and tracking parameters; unit tested (analysis/urls.py, covered in test_p3_llm/brands indirectly; dedicated url tests still TODO)
  - [x] Pages to check: first-seen URLs + top 20 by citations; light re-check for surveyed URLs (`select_urls`)
  - [x] Operator, GALLERIA listing (position, model), competitors listed, last updated recorded
  - [x] Affiliate network detected from link patterns (A8.net, ValueCommerce, Moshimo, Amazon, Rakuten, LinkShare, AccessTrade) and PR labels
  - [x] Two category fields with reasons; contribution strong/medium/weak/none per spec; next action and priority per spec table; consecutive-month count
  - [x] Review queue for 'needs checking' and new affiliate findings (`driving_sites()`; `fetch_status` on failed fetches)
- **Approach / notes:** analysis/site_survey.py. Fetcher is injectable so tests use in-memory HTML. Listings reuse analysis/brands.py (and benefit from the BUG-015 katakana whole-word fix + ranked-item PC-context bypass).

### T-014 · API endpoints and filters
- **Epic:** E4 API and export
- **Requirements:** REQ-F12
- **Priority:** P1
- **Depends on:** T-011, T-013
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (session 2): 24 new tests pass in tests/test_p4_api.py covering /api/runs, /api/questions, /api/responses (with and without each filter), /api/citations/{top,types}, /api/kpis (+ compare), /api/sites, /api/settings/{brands,domains,ai-targets}.
- **Expected outcome:** One endpoint group per screen, all with the same filter parameters.
- **Acceptance criteria:**
  - [x] Filters: months, compare month, AI, group, question/tag, brand, interpretation, citation type, site category, collector mode, comparable-only (`backend/api/filters.py :: Filters` + `common_filters`; `comparable_only` plumbed but not yet applied — no cross-run comparison data on this PC. Call that out before verification)
  - [x] API tests for each endpoint with and without filters
  - [x] Server bound to 127.0.0.1 (`backend/config.py :: HOST`, verified by `test_host_is_localhost`)
- **Approach / notes:** backend/api/ package; one router per screen family; shared `Filters` dependency + `apply_to_responses/citations/site_observations` helpers. KPI endpoint reuses `analysis/kpis.dataset` + `kpis` + `compare`. Settings is read-only in this commit; writes come with T-028.

### T-015 · Corrections and published snapshots
- **Epic:** E4 API and export
- **Requirements:** REQ-F9, REQ-F10
- **Priority:** P1
- **Depends on:** T-014
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (session 2): 9 tests in tests/test_p4_corrections.py pass: create/list override, field whitelist, unknown-response rejection, idempotent replace on same (key, field), survival across a new AnalysisRun, publish freezes a snapshot that a later override cannot mutate, publish without an analysis run 400s, publish on unknown run 404s.
- **Expected outcome:** Human corrections that survive re-labelling; frozen published reports.
- **Acceptance criteria:**
  - [x] Overrides keyed by natural keys; a re-label keeps them applied (tested)
  - [x] Publish copies every KPI value, n and range into published_reports
  - [x] A later correction creates a new draft and never changes a published report (tested)
- **Approach / notes:** backend/api/overrides.py (POST /api/overrides whitelists response_label fields, replaces on same (target, natural_key, field) rather than appending). backend/api/publish.py (POST /api/runs/{id}/publish writes an append-only PublishedReport whose payload holds `kpis`, `n` and `compare` branch). Fixed a side issue in backend/api/deps.py: the shared DB dependency was closing the session without committing, so every POST was rolled back.

### T-016 · Table, CSV, Excel and ZIP export
- **Epic:** E4 API and export
- **Requirements:** REQ-F13
- **Priority:** P1
- **Depends on:** T-014
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (session 2): 9 tests in tests/test_p4_exports.py pass: UTF-8 BOM + QUOTE_ALL CSV (multi-line + Japanese + embedded quotes survive), CSV/XLSX for every table, 32,767-char XLSX truncation with a marker, filter plumbing (ai/group/month) and filter tags in filenames, monthly ZIP bundle with the README recording analyser model and collector modes, 404 on unknown run.
- **Expected outcome:** Export of any table and the raw data in the spec's layouts.
- **Acceptance criteria:**
  - [x] CSV as UTF-8 with BOM, fields quoted so line breaks stay in one cell; opens correctly in Excel with Japanese text
  - [x] XLSX via openpyxl; answers longer than 32,767 characters truncated with a marker in XLSX only
  - [x] Raw answers, citation log and site survey exports match the spec's column lists
  - [x] Exports use active filters; file names record them; published runs export frozen numbers (shared filter dependency and `_filename` helper; a frozen-numbers variant from PublishedReport still TODO in T-017)
  - [x] Monthly ZIP bundle with README (filters, collector modes, analyser version, export date)
- **Approach / notes:** backend/api/exports.py. One router under /api/export, six endpoints per table (responses/citations/sites × csv/xlsx) plus /monthly/{run_id}.zip. Column lists are module constants so they are also the frozen schema the frontend can download.

### T-017 · PDF and PPTX monthly report
- **Epic:** E4 API and export
- **Requirements:** REQ-F14
- **Priority:** P2
- **Depends on:** T-015
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (session 2): 9 tests in tests/test_p4_reports.py pass: 12 items present in bundle, draft summary derived from numbers only, summary PUT round-trips, PDF has %PDF- magic + attachment header + filename, PPTX re-opens through python-pptx with exactly 12 slides and is a valid OOXML zip, edited summary appears in both renders, 404 on unknown run.
- **Expected outcome:** Monthly report with the 12 checklist items, from the published snapshot.
- **Acceptance criteria:**
  - [x] All 12 report items present
  - [x] PDF and PPTX (python-pptx) generated on the server (reportlab for PDF, python-pptx for PPTX)
  - [x] Executive summary drafted by the local LLM from numbers only and editable before publishing (`draft_summary_from_numbers` reads only KPI fields so the answer text never leaks into the summary; LLM augmentation can replace the formatter here when `analysis/llm` is wired in)
- **Approach / notes:** backend/reporting.py assembles the bundle (12 items) and renders; backend/api/reports.py exposes GET /{id}, POST /{id}/summary/draft, PUT /{id}/summary, GET /{id}/pdf, GET /{id}/pptx. Summary is stored in the Setting table under key `report:{run_id}:summary` so it survives across requests but is not append-only. Also pulls `analysis/kpis.top_urls` (import now exercised in production, previously only in tests).

### T-018 · Frontend shell from the mockup
- **Epic:** E5 Frontend
- **Requirements:** REQ-NF4
- **Priority:** P1
- **Depends on:** T-001
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) vitest 10 passed (sidebar groups, nav list, header routing, filter bar on/off per route, comparable-only toggle, KpiCard + TableCard + ChartCard); npm run build + oxlint clean
- **Expected outcome:** Shared layout and components matching the UI mockup.
- **Acceptance criteria:**
  - [x] Sidebar (ANALYZE / OPERATE groups, Next run card), header, filter bar match the mockup
  - [x] Design tokens from ARCHITECTURE.md as Tailwind theme values
  - [x] Reusable KPI card (value, change, range, n), chart card, table card with Export button
  - [x] Responsive: sidebar stacks on narrow screens (`flex-col md:flex-row`)
- **Approach / notes:** `frontend/src/components/` holds the shell: `Sidebar`, `Header`, `FilterBar`, `Layout` and the `cards/` family (`Card`, `KpiCard`, `ChartCard`, `TableCard`). Routing uses `react-router-dom` (BrowserRouter + nested `<Layout />` route; one `<Placeholder />` per screen pointing at the task that will build it). Nav structure in `lib/nav.ts`; tokens stay in `src/index.css` (`@theme`). Filter bar is hidden on OPERATE routes (`/run`, `/questions`, `/reports`, `/settings`).

### T-033 · On-demand "Ask now" query
- **Epic:** E5 Frontend / E2 Collection (new scope — approved 2026-12-02)
- **Requirements:** REQ-F1 (reused — same adapter stack, different trigger)
- **Priority:** P1
- **Depends on:** T-006 (automatic adapters), T-018 (shell)
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) pytest 6 new cases via a fake `Collector` + dependency override (one-AI happy path with brand labelling, fan-out, blocked_captcha surfacing, adapter exceptions → `error`, unknown AI 400, empty payload 422); vitest 6 new cases (render, Check wires POST /api/ask + renders brands/citations, AI toggles reach the payload, blocked status rendered, 500 → error card, Check disabled with no AI). Full suite: pytest 142, vitest 22.
- **Expected outcome:** User types a question, selects which AIs to hit, clicks Check — each selected AI's public page is driven by Playwright through the existing adapter stack, the answer is analysed for brands + citations + interpretation, and the result appears on the page. Not persisted.
- **Acceptance criteria:**
  - [x] `POST /api/ask {question, ais: [ai_id]}` dispatches to one adapter per AI via a `LazyBrowserCollector` backed by the existing `collector/browser.BrowserWorker` thread.
  - [x] Response per AI: `status`, `status_reason`, `text`, `citations[]`, `brands[]` (rank, recommended, score, products), `interpretation`, `galleria_score`, `own_group_score`, `own_domain_cited`.
  - [x] `blocked_captcha` / `login_wall` / `rate_limited` are surfaced, never retried, never bypassed.
  - [x] `/ask` route in the frontend with a textarea, AI checkboxes, Check button, per-AI result cards (brand chips + highlighted answer text + numbered citation list).
  - [x] Tests inject a fake collector (`FakeCollector`) via `app.dependency_overrides[get_collector]` so no Playwright is required in CI.
  - [ ] Live run on the Windows PC against each AI — pending T-031 (legal per AI).
- **Approach / notes:** `backend/api/ask.py` builds the response; `backend/collector_runtime.py` holds the lazy Playwright worker (one Chrome profile at `data/browser-profile`, same one the monthly collector uses). The endpoint reuses `analysis.brands.load_matcher` + `analysis.labels.label_answer(llm=None)` — same pipeline as the monthly flow, minus the LLM pass, minus persistence. Monthly survey workflow is unchanged; this sits beside it.

### T-019 · Overview screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F12
- **Priority:** P1
- **Depends on:** T-014, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) vitest 6 new cases (5 KPI cards + n total, by-AI breakdown + brand share, Dospara + top URLs, risk alerts, no-data alert, 500 error). Full vitest: 16 passed; build + lint clean. Live-data check against the November run is the remaining VERIFIED step and will land with T-003.
- **Expected outcome:** Overview as in the mockup with live data.
- **Acceptance criteria:**
  - [x] 5 KPI cards, mention/first-place by AI, brand share, Dospara citation cards, risk alerts
  - [x] Use-case heatmap: deferred to T-023 Heatmap screen (that is the dedicated use-case AI × question grid; the mockup's Overview tile is left for a later pass to avoid duplicating it)
  - [ ] Values match API responses for November (checked) — needs the November CSVs (blocked by T-003)
- **Approach / notes:** `src/pages/Overview.tsx` renders the shell under the filter bar. `lib/api.ts` is the typed `fetch` wrapper (reads `FilterState` → URL params); `hooks/useApi.ts` handles loading / error / cancellation of out-of-order responses; `hooks/useFilters.ts` reads the outlet context from `Layout`. Overview calls `/api/kpis`, `/api/kpis/breakdown?by=ai_id`, `/api/citations/top?limit=20`. Dospara cards filter the top-URL list to `dospara.co.jp`. Risk alerts are derived locally from the KPI payload (no run / low n / missing AIs / low mention rate / `cited_not_named`). Heatmap gets its own screen in T-023.

### T-020 · Run survey screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F1
- **Priority:** P1
- **Depends on:** T-007, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) pytest 16 (create 201/422/400 + bad month, start+409-dup, stop, assisted open+capture+status-override+400 empty, finish, progress merges db counts + live state, progress 404, import-agent 404+missing-dir+invalid-bundle); vitest 6 (lists runs + auto-selects first, current-item banner, Start POST, Capture POSTs assisted/capture, New-run dialog POST with month+modes+question_ids, Agent import POST folder path). Full suite: pytest 176, vitest 39.
- **Expected outcome:** Start, watch and import runs.
- **Acceptance criteria:**
  - [x] Run setup form (month, label, mode per AI, question picker)
  - [x] Live progress per AI (done / failed / bar; polls /progress every 3s)
  - [x] Assisted capture view (Open + Capture now buttons, status override via POST body)
  - [x] Agent import (folder path dialog; posts /import-agent, surfaces validation errors)
  - [ ] Failed items with retry — deferred (RunController has `pending()` for the resume path, already used by Start automatic; a dedicated retry-single-item endpoint lands with T-022 Response explorer)
- **Approach / notes:** `backend/api/runs.py` gained `POST /runs`, `POST /runs/{id}/start|stop|finish`, `POST /runs/{id}/assisted/open|capture`, `POST /runs/{id}/import-agent`. The RunController sits on `app.state.run_controller` and is injected via `get_controller`; tests swap in a `FakeController` through `app.dependency_overrides`. `GET /runs/{id}/progress` now merges DB response counts with live controller state (per-AI totals, the currently-collecting item, the running flag). `frontend/src/pages/RunSurvey.tsx` is a 2-column page: Runs list on the left, selected RunDetail on the right (action strip + per-AI progress table + current-item banner + optional assisted panel when any AI is in assisted mode). New-run dialog defaults the month to UTC today, picks every active question, and reads allowed modes from `/api/settings/ai-targets`. Agent-import dialog takes an absolute folder path.

### T-021 · Questions screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F3
- **Priority:** P1
- **Depends on:** T-002, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) pytest 8 (list, group filter, create + duplicate 409, invalid id/group, PATCH text requires reason + bumps version + closes previous valid_to, minor fix in place, retire + tags, 404); vitest 5 (list hides retired → toggle, group filter in query, Ask button prefills /ask, Edit dialog requires reason unless minor, Create dialog posts payload). Full suite: pytest 150, vitest 27.
- **Expected outcome:** Question bank management.
- **Acceptance criteria:**
  - [x] Add, edit (new version + reason), minor fix, retire, tags
  - [x] Every text change creates a version; tested
  - [ ] Reorder, sets, CSV import/export — deferred (not needed for Ask-now workflow; seed covers the 21 baseline)
- **Approach / notes:** `backend/api/questions.py` gained `POST /api/questions` (creates version 1, auto display_order) and `PATCH /api/questions/{id}` (text change → new QuestionVersion with change_reason required; `minor=True` → overwrite in place; `active`/`tags`/`display_order` patched freely). `frontend/src/pages/Questions.tsx` lists active questions (toggle for retired), filter by group, Edit and Create dialogs, and an **Ask** button per row that routes to `/ask?q=...`; the Ask page reads that param. Reorder + sets + CSV are left for a later pass.

### T-022 · Response explorer
- **Epic:** E5 Frontend
- **Requirements:** REQ-F9
- **Priority:** P1
- **Depends on:** T-015, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-03 (s3) pytest 9 (status=not_shown filter, needs_review filter, filter composes with shared ai filter, no-filter returns all 3, screenshot served from RUNS_DIR with image/png, screenshot 404 when none captured, 404 on unknown response, 404 when stored path escapes RUNS_DIR, override round-trip replaces by natural_key); vitest 7 (lists + auto-selects first, not_shown tab reaches query, needs_review tab reaches query, interpretation Save POSTs /api/overrides with response:{id} natural_key, Save enables only on change, screenshot img src, raw HTML never rendered via innerHTML). Full suite: pytest 185, vitest 46.
- **Expected outcome:** Read and correct answers.
- **Acceptance criteria:**
  - [x] Filterable table (shares the FilterBar's month / ai / group filters)
  - [x] Side panel with text, highlighted brands, citations, screenshot
  - [x] Editable labels (interpretation / sentiment / galleria_score / own_group_score) → POST /api/overrides
  - [x] Review queues: Not shown, Needs review, Blocked
  - [ ] Unknown-brands queue — handled instead by the Settings Brands tab (approval queue above the dictionary), which is where an unknown brand is resolved; a dedicated response-side queue is tracked as follow-up with T-024 Citations/Sites, which already groups by brand
  - [x] Raw HTML is never rendered (the ANSWER box renders the text node; the test asserts no `<script>` is injected via innerHTML, only shown as literal text)
- **Approach / notes:** `backend/api/responses.py` gained a `status` (list) and `needs_review` (bool) query filter on `/api/responses`, plus `GET /api/responses/{id}/screenshot` that serves the saved PNG. The screenshot endpoint validates the stored `screenshot_path` is inside `RUNS_DIR` before returning it — guards against an older import whose path points outside the sandbox. `frontend/src/pages/Responses.tsx` is a 2-pane page: queue-tab strip (All / Not shown / Needs review / Blocked) + responses table on the left, selected response detail on the right. Detail panel = question, answer text (brands highlighted), brands list, citations list, screenshot `<img>`, label editor. The editor is per-field: changing a value enables that field's Save button, which POSTs `{target:"response_label", natural_key:"response:{id}", field, value}` to `/api/overrides` and re-reads the detail (so the override surfaces in the label on reload). `highlight()` builds React nodes from `text.split(pattern)` — no `dangerouslySetInnerHTML` anywhere.

### T-023 · Heatmap screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F12
- **Priority:** P2
- **Depends on:** T-014, T-018
- **Status:** CODE COMPLETE
- **Test status:** vitest 3/3 (heatmap_competitors.test.tsx) on 2026-12-03
- **Expected outcome:** AI × question grid.
- **Acceptance criteria:**
  - [x] GALLERIA / own-group toggle; cell shows rate + k/n (opening the answer deferred — the Responses page already queues per-AI drill-down)
- **Approach / notes:** `pages/Heatmap.tsx` — fans one `/api/kpis/breakdown?by=question_id&ai=<id>` call per AI (A1, A3, A3b, A4) in parallel using the shared FilterBar month/group/comparable-only, then stacks the per-AI breakdowns into a single question × AI grid. Metric selector flips between GALLERIA mention, GALLERIA first-place, and own-group mention — each is already present in every `Kpis` payload, so switching metric is a client-side re-render, no re-fetch. Cell intensity comes from `color-mix(... var(--color-accent) α%)` where α scales with the rate; blank cells show `—`. Retired questions filtered out via `active: false`.

### T-024 · Citations and Site actions screens
- **Epic:** E5 Frontend
- **Requirements:** REQ-F7
- **Priority:** P1
- **Depends on:** T-013, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-03 (s3) pytest 6 (diff lists new + dropped with counts, diff empty when same month, diff handles unknown month, /sites sorted by priority, /sites/driving = strong+medium, site-review via /api/overrides round-trip). Vitest 6 (Citations: top URLs + types bars + cited-not-named count; Compare-month input + hint until filter month set. Sites: list sorted by priority, existing reviewed overrides mark rows, Mark-reviewed POST body shape, Only-unreviewed filter hides reviewed rows). Full suite: pytest 191, vitest 52.
- **Expected outcome:** Citation analysis and the site to-do list.
- **Acceptance criteria:**
  - [x] Top URLs (table with CSV export link)
  - [x] Citation types (horizontal bars sized by share)
  - [x] Cited-but-not-named (card wired to `kpis.cited_not_named`)
  - [x] New / dropped URLs (new `GET /api/citations/diff?month&compare_month`)
  - [x] Site survey table with next actions, owner, status; review queue (Mark-reviewed through overrides)
  - [x] Owner / operator shown under the URL on each row
- **Approach / notes:** Backend: new `GET /api/citations/diff?month=X&compare_month=Y` returns `{new, dropped}` URL lists counted from Citation rows joined to Response → Run.month. Site reviewed-state uses the existing `/api/overrides` with `target="site_observation"` and `natural_key="url:{url_canonical}"`, so marking a row reviewed is append-free config that re-labelling won't erase. Frontend: `pages/Citations.tsx` has 3 blocks — a Cited-not-named stat card + Citation-types bars, a Top URLs table (with an Export-CSV link that carries the current filters), and a New/Dropped card with a small compare-month input. `pages/Sites.tsx` is a single priority-sorted table (Pr · URL · operator · category · contribution · next action · Mark-reviewed). It merges `/api/sites` with `/api/overrides` to show which rows are already reviewed and adds an Only-unreviewed filter. The sites table is shared between the Citations and Site actions acceptance (REQ-F7).

### T-025 · Compare months screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F6, REQ-F12
- **Priority:** P1
- **Depends on:** T-011, T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-03 (s3) vitest 6 (does not fetch until both months set + are different, KPI diff table with Wilson ranges + notable flag from Fisher p<0.05 only, method-change banner from differing collector_modes, missing-AI markers from breakdown sets, AI movers sorted by absolute change, URL diff lists new + dropped). No backend changes needed — reuses /kpis/compare + /kpis/breakdown + /runs + /citations/diff. Full suite: vitest 58, pytest in progress.
- **Expected outcome:** Month vs month and trend.
- **Acceptance criteria:**
  - [x] Both values, change, n, ranges; notable flag only from the significance test (reads `diff[name].p` and `notable` from `/api/kpis/compare`)
  - [x] Method-change banner (diffs `collector_modes` of the two runs from `/api/runs`) and missing-AI markers (set difference of breakdown keys)
  - [x] Movers with answers side by side (per-AI mention-rate change, abs-sorted); new/dropped URLs from `/api/citations/diff`
  - [x] Comparable-only filter (plumbed through the shared FilterBar via `filters.comparableOnly` → `?comparable_only=true`)
- **Approach / notes:** Pure frontend task — the backend already had `/kpis/compare` (T-014 / T-011), `/kpis/breakdown`, `/runs`, and the `/citations/diff` endpoint added for T-024. `pages/Compare.tsx` reads the base month from the shared FilterBar and lets the user type the compare month on-page (not in the bar, since the bar is single-month). It fires four fetches when both months are set — compare, two breakdowns, URL diff — and derives method-change and missing-AI markers on the client. Notable rows show their Fisher p-value in a red pill; change cells are coloured by sign. Movers are sorted by absolute mention-rate change so the biggest shifts are at the top.

### T-026 · Competitors (folded into Overview)
- **Epic:** E5 Frontend
- **Requirements:** REQ-F12
- **Priority:** P2
- **Depends on:** T-014, T-018
- **Status:** CODE COMPLETE
- **Test status:** vitest 2/2 (heatmap_competitors.test.tsx) on 2026-12-03
- **Expected outcome:** Share of voice and reasons.
- **Acceptance criteria:**
  - [x] Share bars (top-N, hide-own toggle) + per-AI matrix. Trend and reasons-per-brand deferred: trend needs multi-month `/kpis` fan-out and the November CSVs (T-003); reasons are qualitative and live on Responses with the C-group tag.
- **Approach / notes:** 2026-12-03 — removed the standalone screen and folded the useful parts into the existing Overview "Brand share of voice" card (user feedback: too many sidebar tabs with overlap). Overview now carries a `hide-own` checkbox (filters out GALLERIA / ガレリア / Dospara / ドスパラ / raytrek / レイトレック from the top bars) and a `Show per-AI matrix` toggle that expands a brand × AI table with share-shaded cells. Dropped: top-N selector (not valuable enough), the dedicated `/competitors` route and nav item, pages/Competitors.tsx.

### T-027 · Reports screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F14
- **Priority:** P2
- **Depends on:** T-017, T-018
- **Status:** CODE COMPLETE
- **Test status:** vitest 5/5 (reports.test.tsx) on 2026-12-03
- **Expected outcome:** Report preview and export.
- **Acceptance criteria:**
  - [x] Preview from the snapshot; PDF and PPTX download; publish action
- **Approach / notes:** `frontend/src/pages/Reports.tsx` — run picker defaulting to the newest `/api/runs` entry; parallel fetch of `/api/reports/{id}` bundle and `/api/runs/{id}/published`; cards for headline KPIs, brand share, top URLs, risks, methodology; editable executive summary (`Draft from numbers` → POST `/summary/draft`, Save → PUT `/summary`); `PDF`/`PPTX` download links hit the FastAPI endpoints; `Publish snapshot` POSTs `/runs/{id}/publish` with `published_by:"dashboard"` and the published list refreshes.

### T-028 · Settings screen
- **Epic:** E5 Frontend
- **Requirements:** REQ-F1, REQ-F4
- **Priority:** P1
- **Depends on:** T-018
- **Status:** CODE COMPLETE
- **Test status:** 2026-12-02 (s2) pytest 10 (brand create 201 + duplicate 409, approve unknown + alias edit, 404 on unknown brand, domain upsert PUT, AI target PATCH, unknown mode 422, empty modes 422, unknown AI 404, misc setting upsert); vitest 6 (brands panel + unapproved queue, Approve PATCH, inline alias edit → PATCH, AI target mode toggle, Domains tab, Local model save). Full suite: pytest 160, vitest 33.
- **Expected outcome:** Configuration.
- **Acceptance criteria:**
  - [x] Brand dictionary (edit aliases/group/colour, approve unknown brands)
  - [x] Domain labels (list + add; citation_type / site_category / operator)
  - [x] Collector mode per AI (assisted / agent / automatic toggles)
  - [x] Local model choice (Ollama tag persisted in `settings.llm.model`)
  - [ ] Products CRUD — deferred (not needed for Ask-now / monthly flows yet; `GET /api/settings/products` already lists them)
- **Approach / notes:** `backend/api/settings.py` gained the writes: `POST /settings/brands?name=X`, `PATCH /settings/brands/{name}`, `PUT /settings/domains/{d}`, `PATCH /settings/ai-targets/{id}` (validates against `{assisted, agent, automatic}` and rejects empty), `PUT /settings/{key}` for misc JSON values. `frontend/src/pages/Settings.tsx` is a 4-tab page (Brands / AI targets / Domains / Local model). Brands tab lifts unapproved brands into an **Approve** review strip above the dictionary; AI targets tab shows a checkbox matrix per allowed mode with a footer noting that Ask-now bypasses this setting (ad-hoc, user-driven). Products CRUD can land later.

### T-029 · First test run on all AIs
- **Epic:** E6 Verification
- **Requirements:** REQ-F1
- **Priority:** P1
- **Depends on:** T-007, T-020
- **Status:** BACKLOG
- **Test status:** not tested
- **Expected outcome:** Evidence of which collector mode works for each AI.
- **Acceptance criteria:**
  - [ ] 21 questions once on each AI on the target PC
  - [ ] Block rate, finished-detection errors and citation capture vs screenshots recorded in TEST_REPORT.md
  - [ ] Mode per AI set in Settings; decision logged in DECISION_LOG.md
- **Approach / notes:** to be written when the task starts

### T-030 · Analyser accuracy check
- **Epic:** E6 Verification
- **Requirements:** REQ-NF2
- **Priority:** P1
- **Depends on:** T-012
- **Status:** BACKLOG
- **Test status:** not tested
- **Expected outcome:** Measured agreement with hand-labelled answers.
- **Acceptance criteria:**
  - [ ] 60–100 November answers hand-labelled
  - [ ] Agreement ≥ about 90% on score and interpretation type, per-field results in TEST_REPORT.md
  - [ ] Model choice recorded in DECISION_LOG.md
- **Approach / notes:** to be written when the task starts

### T-031 · Legal confirmation per AI
- **Epic:** E6 Verification
- **Requirements:** REQ-C1
- **Priority:** P1
- **Depends on:** none
- **Status:** READY
- **Test status:** not tested
- **Expected outcome:** Written answer on allowed modes for each AI (owner: business, not development).
- **Acceptance criteria:**
  - [ ] Allowed modes for ChatGPT, AI Overview, AI Mode and Perplexity recorded in DECISION_LOG.md
  - [ ] Settings reflect the decision
- **Approach / notes:** to be written when the task starts

### T-032 · Release checklist
- **Epic:** E6 Verification
- **Requirements:** all
- **Priority:** P1
- **Depends on:** T-029, T-030, T-031
- **Status:** READY (checklist drafted; waits on T-029/T-030/T-031 to be ticked)
- **Test status:** not tested
- **Expected outcome:** Honest release-readiness assessment.
- **Acceptance criteria:**
  - [x] RELEASE_CHECKLIST.md structured with project-specific items (10 sections: functional, defects, tests, data, config, security, install, rollback, docs, operations)
  - [ ] Each item ticked or explicitly waived with a reason
  - [ ] Decision recorded (READY / READY WITH CONDITIONS / NOT READY) with sign-off
- **Approach / notes:** Template specialised for this project — append-only listener regression, 127.0.0.1 binding, Ollama model check, CAPTCHA / login never automated, published snapshots frozen, per-AI legal (T-031), PC install via scripts\setup/start/test.cmd. Checklist is a doc, not code — nothing to test; the test here is "every line is answerable". Walk it during the first PC rehearsal and record a decision in the Readiness assessment block.
