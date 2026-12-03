# Bug Tracker

| ID | Severity | Title | Status | Found | Fixed | Verified |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-018 | high | Re-entrant import of a run folder failed with `UNIQUE constraint failed: question_set_snapshots.run_id` when `/import-agent` was followed by `/finish` | Fixed | 2026-12-03 | 2026-12-03 | 2026-12-03 |
| BUG-017 | high | POST /api/ask returned 422 "Field required: query.request" from the running backend (worked only in tests) | Fixed | 2026-12-03 | 2026-12-03 | 2026-12-03 |
| BUG-016 | high | Frontend shell rendered a blank page because `App.tsx` nested a second `<BrowserRouter>` inside the one in `main.tsx` | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-015 | high | "モデル" (the Japanese word "model") was counted as Dell | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-004 | medium | "VRAM 16GB" also read as 16 GB of RAM | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-003 | medium | scripts\start.cmd shows an error on the PC | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-002 | medium | Model check fails with 404: configured "qwen2.5" is read by Ollama as "qwen2.5:latest" | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-001 | low | tracker.py crashes when a note contains a backslash | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |

## Details

### BUG-016 · Frontend shell rendered a blank page (nested Routers)
- **Severity:** high (T-018 could not be used at all)
- **Steps to reproduce:** Start the backend after building the frontend (`scripts\start.cmd`), open http://127.0.0.1:8765 in a browser.
- **Expected vs actual:** Expected the sidebar + Overview placeholder. Actual: an empty page. The browser console threw "You cannot render a <Router> inside another <Router>. You should never have more than one in your app.", so React unmounted the root and left nothing in `#root`. The vitest suite wrapped the shell in `MemoryRouter` itself, so the bug never surfaced there.
- **Root cause:** `main.tsx` (from T-001) already wrapped `<App />` in `<BrowserRouter>`. The new `App.tsx` from T-018 added a second `<BrowserRouter>` around its `<Routes>`.
- **Fix:** Removed the extra `<BrowserRouter>` from `App.tsx`; kept the one in `main.tsx`. Updated the smoke test to wrap `<App />` in `<MemoryRouter>` since it is no longer self-contained.
- **Verification:** Executed the production bundle in jsdom — root now contains 5202 chars with "ANALYZE" and "Overview" present. Live backend reload on http://127.0.0.1:8765 serves the fixed bundle (`index-BMh3_zTt.js`).

### BUG-001 · tracker.py crashes when a note contains a backslash
- **Severity:** low (internal tool)
- **Steps to reproduce:**
  1. `python scripts/tracker.py set T-010 "CODE COMPLETE" --note "scripts\\check-model.cmd"`
- **Expected:** status and note updated
- **Actual:** `re.PatternError: bad escape \\c`
- **Root cause:** user text was used as a regex replacement template
- **Fix:** replacements passed as functions, so text is inserted literally
- **Verification:** same command succeeds and the note shows the backslash

### BUG-002 · Model check fails with 404 on the run PC
- **Severity:** medium (blocks analysis on the PC)
- **Steps to reproduce:**
  1. On the PC with qwen2.5:7b and qwen2.5:3b installed, run `scripts\check-model.cmd`
- **Expected:** the model answers in JSON
- **Actual:** `HTTPStatusError: 404 Not Found` for /api/chat
- **Root cause:** the default model name had no tag; Ollama resolves an untagged name to `:latest`, which is not installed. The pre-check compared names without tags, so it did not catch it.
- **Fix:** default model `qwen2.5:7b`; the client resolves an untagged name to an installed tag (prefers 7b) and reports HTTP errors with Ollama's message.
- **Verification:** 2 new tests pass in the workspace; re-run of scripts\check-model.cmd on the PC passed (user report, 2026-12-02).

### BUG-003 · scripts\start.cmd shows an error on the PC
- **Severity:** medium (app cannot be opened)
- **Steps to reproduce:** run `scripts\start.cmd` on the PC
- **Expected:** server starts and the dashboard opens
- **Actual:** an error is shown (exact message not yet received)
- **Root cause:** suspected: the browser was opened before the server was ready, giving a connection error. To confirm with the message.
- **Fix:** `python -m backend --open` opens the browser only after /health answers; start.cmd checks for the venv and pauses on failure so the message stays visible.
- **Verification:** server start and GET / tested in the workspace; on the PC start.cmd now opens the dashboard (user screenshot, 2026-12-02). Exact original message was not captured.

### BUG-018 · Re-entrant import of a run folder failed with UNIQUE constraint on question_set_snapshots.run_id
- **Severity:** high (blocks the `/import-agent` → `/finish` flow for any run collected through the agent)
- **Steps to reproduce:**
  1. `POST /api/runs` to create a run id R with `modes` all `agent`.
  2. `POST /api/runs/R/import-agent` pointing at a prepared folder → 200.
  3. `POST /api/runs/R/finish` → 500 `UNIQUE constraint failed: question_set_snapshots.run_id`.
- **Expected:** `/finish` closes the run and leaves one question-set snapshot row per run.
- **Actual:** both endpoints invoke `backend.importer.import_run`, which unconditionally inserted a `QuestionSetSnapshot(run_id=R, …)`. The second insert violated the UNIQUE on `run_id`.
- **Root cause:** the importer treated snapshot creation as always-new instead of upsert-per-run.
- **Fix:** before inserting, `import_run` now looks up any existing snapshot for the run; present → merge `question_version_ids`, absent → insert.
- **Verification:** 2026-12-03 live run — re-ran the full flow on a synthesised agent-run folder; `/finish` returned 200 and the run now carries exactly one snapshot. KPIs for 2026-11 then showed 4 rows, 3 collected, share-of-voice = GALLERIA / マウスコンピューター / FRONTIER / ドスパラ after `python -m analysis.pipeline 2 --no-llm`.

### BUG-017 · POST /api/ask returned 422 "Field required: query.request"
- **Severity:** high (blocked T-033 Ask-now from the UI; worked only in tests)
- **Steps to reproduce:** hit the running backend with a valid body: `curl -X POST http://127.0.0.1:8765/api/ask -H 'content-type: application/json' -d '{"question":"smoke","ais":["A1"]}'`
- **Expected:** 200 with adapter results
- **Actual:** `422 {"detail":[{"type":"missing","loc":["query","request"],"msg":"Field required","input":null}]}`
- **Root cause:** `get_collector(request)` in backend/api/ask.py had no type annotation. FastAPI could not tell it was meant to receive the ASGI Request and treated `request` as a required query parameter named "request". Pytest never caught this because the ask tests override the `get_collector` dependency via `app.dependency_overrides` and thus skip real signature resolution.
- **Fix:** annotated `get_collector(request: Request)` (added `Request` to the `fastapi` imports).
- **Verification:** 2026-12-03 live smoke on the running backend — `/api/ask` now returns 200. Existing 6 tests/test_p4_ask.py still pass. Reported by user from the UI.

### BUG-015 · "モデル" was counted as Dell
- **Severity:** high (would inflate Dell's share of voice; AI answers say "モデル" constantly)
- **Steps to reproduce:** `BrandMatcher.analyse("最新のモデルを紹介します")` → Dell found.
- **Expected:** no brands found
- **Actual:** Dell counted, because the katakana alias "デル" sat inside "モデル"
- **Root cause:** katakana aliases matched as substrings; any adjacent katakana character fell inside the match
- **Fix:** all-katakana aliases now use katakana-boundary lookarounds `(?<![゠-ヿ]){alias}(?!...)` (analysis/brands.py). Also dropped the DAIV alias "ダイブ" (ordinary word "dive"); `seed()` reconciles existing DB rows on startup.
- **Verification:** 4 new parametrised cases in tests/test_p3_brands.py, all 85 tests pass.

### BUG-004 · "VRAM 16GB" also read as 16 GB of RAM
- **Severity:** medium (wrong recommended-spec data)
- **Steps to reproduce:** `specs("VRAM 16GB、メモリ 32GB")`
- **Expected:** ram_gb [32]
- **Actual:** ram_gb [16, 32]
- **Root cause:** the RAM pattern matched the "RAM" inside "VRAM"
- **Fix:** `(?<!V)RAM` in analysis/labels.py
- **Verification:** test_specs_full_width_and_units passes
