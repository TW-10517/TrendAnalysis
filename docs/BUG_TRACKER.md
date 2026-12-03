# Bug Tracker

| ID | Severity | Title | Status | Found | Fixed | Verified |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-017 | critical | Monthly report headline mention / first-place rates always empty; every report said 'small sample' | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-018 | critical | Japanese text in the PDF report printed as blank boxes (no CJK font) | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-019 | critical | Published reports were rebuilt from live data, so later corrections changed them | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-020 | high | AI answer text starting with = + - @ became a formula in Excel/CSV exports | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-021 | high | AI Overview display rate always 100% (not_shown rows removed before counting) | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-022 | high | Corrections ignored in exports and own-group rate; override values not validated (500 errors) | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-023 | high | Prose top pick scored 1; '公式HP' counted as HP; 'マウスとキーボード' counted as Mouse Computer | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-024 | medium | KPI endpoints ignored tag, collector mode and comparable-only filters | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-025 | medium | Export file names took raw query text (header injection, crash on full-width digits) | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-026 | medium | Markup characters in the summary crashed the PDF | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-027 | medium | Month-over-month change computed as previous - current; reports never compared months | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-028 | medium | Pages naming only GALLERIA or only a competitor were filed as official sites | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-029 | medium | Monthly report contents incomplete vs spec: heatmap not AI x question, risks without quotes, no reasons, no next actions with data, no run log, spec-match KPI missing | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-030 | low | /api/sites total = page length; re-surveying a run adds duplicate observations; responses export lacks some spec columns | Fixed | 2026-12-03 (P3-4 review) | 2026-12-03 | 2026-12-03 |
| BUG-031 | high | PDF/PPTX of a report published before the BUG-029 rework failed (renderer assumed the new item shape) | Fixed | 2026-12-03 (code review) | 2026-12-03 | 2026-12-03 |
| BUG-032 | low | Risk quote never fell back to the ドスパラ passage (first lookup always returned text) | Fixed | 2026-12-03 (code review) | 2026-12-03 | 2026-12-03 |
| BUG-016 | high | Site survey (T-013) did not follow the spec: contribution judged from page ranks only, generic next actions, own-page SEO marked "no action", streak counted any month, driving list ignored GALLERIA listing | Fixed | 2026-12-03 (merge check) | 2026-12-03 | 2026-12-03 |
| BUG-015 | high | "モデル" (the Japanese word "model") was counted as Dell | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-005 | high | Duplicate captures (double click, capture during automatic run) made a run impossible to finish | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-006 | high | A half-written last line after a crash broke resume, progress and import | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-007 | medium | Answer text or a reCAPTCHA script could set rate_limited / blocked_captcha | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-008 | medium | Citations from a crashed capture were imported twice | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-009 | medium | A malformed port in a cited URL crashed the import | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-010 | medium | Path check let "/x" and "C:x" through on Windows | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-011 | medium | Invalid run settings left a half-created run; legal-allowed modes not enforced; finished runs could start collecting | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-012 | low | November citations always attached to attempt 1 | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-013 | low | Browser start failure made each item wait 300 s; timeouts recorded as parse_failed | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-014 | low | AI Mode fell back to the page's main element and could save a normal results page | Fixed | 2026-12-02 (code review) | 2026-12-02 | 2026-12-02 |
| BUG-004 | medium | "VRAM 16GB" also read as 16 GB of RAM | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-003 | medium | scripts\start.cmd shows an error on the PC | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-002 | medium | Model check fails with 404: configured "qwen2.5" is read by Ollama as "qwen2.5:latest" | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |
| BUG-001 | low | tracker.py crashes when a note contains a backslash | Fixed | 2026-12-02 | 2026-12-02 | 2026-12-02 |

## Details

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

### BUG-005 to BUG-014 · Findings of the P1-P2 code review (2026-12-02)
Independent review of `feature/p1-p2-foundation-collection` against `main`; each finding was reproduced by the reviewer. Verdict before fixes: FAIL for merge. All ten fixed in commit "fix: address P1-P2 code review findings 1-10"; each has a regression test named `test_review<N>_...` in tests/test_p1_foundation.py or tests/test_p2_collection.py (15 tests). Re-applied on top of P4 on 2026-12-03 (branch integrate/review-fixes): full suite 151 passed.

### BUG-016 · Site survey (T-013) did not follow the spec
- **Severity:** high (wrong next-action list and priorities for the marketing teams)
- **Found:** 2026-12-03, comparing the PC session's T-013 with the cloud session's version and the survey spec
- **Actual:** contribution came from the competitor's rank on the page, not from matching the citing answers' competitors; next actions were generic English text; own official pages got "No action" instead of 自社SEO強化; the streak counted any month the URL was cited; "driving" sites included pages where GALLERIA is listed; own_products_linked checked the page's own domain
- **Fix:** spec contribution (answers vs page, cited sentence, competitor's own site), the spec's action table and priority conditions (1 = highest), streak of consecutive strong/medium months, driving list = GALLERIA not listed + strong/medium (also in GET /api/sites/driving), own-product links read from the page's links
- **Verification:** tests updated and added in tests/test_p3_sites.py (21 pass), full suite 154 pass

### BUG-017 to BUG-030 · Findings of the Phases 3-4 code review (2026-12-03)
Independent review of P3-P4 (analysis/, backend/api/, backend/reporting.py); verdict before fixes: FAIL for merge. Each fixed finding has a regression test in tests/test_review_p34.py (24 tests). Full suite after the fixes: 179 passed. BUG-029 (report contents) is scheduled with T-017; BUG-030 is low priority.

### BUG-029 / BUG-030 · Fix (2026-12-03)
- BUG-029: the report now follows the spec: cover + 12 items (summary, KPIs with by-AI / by-group / vs previous month or baseline and spec match, big-word interpretation, AI × question heatmap with GALLERIA and own-group scores, share of voice, reasons, citation analysis with top 20 URLs / categories / third-party pages without GALLERIA / cited-not-named per AI / new and dropped URLs, driving sites and top 10 next actions, risk alerts quoting the AI, question and text, up to 3 recommended actions with evidence, run log, design proposals). PDF and PPTX render each item as text plus a real table. Spec match shows a note while the products table is empty.
- BUG-030: /api/sites total is the full count; a URL re-surveyed in one run shows only its latest observation; the responses export adds brands_all, products, reasons, specs, cited_urls, misinformation.
- Regression tests: tests/test_bug029_030.py (9). Full suite 188 passed.

### BUG-031 / BUG-032 · Code review of BUG-029/030, T-018, T-019 (2026-12-03)
Code Review skill: 2 CLAUDE.md compliance reviewers (no violations), 2 independent bug reviewers (both found the same 2 issues, confirmed against the code).
- BUG-031: frozen reports keep their stored shape, so `section()` now falls back to the item's stored values instead of failing the download. Test: test_report_published_in_old_format_still_downloads.
- BUG-032: `_quote` takes several words and quotes around the first found (GALLERIA, ガレリア, ドスパラ). Test: test_risk_quote_falls_back_to_dospara.
Suite: 196 passed.
