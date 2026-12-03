# Release Checklist — AI Recommendation Monitor

Release: v1.0 (first production use) · Date: _____ · Assessed by: _____

Scope: first monthly run usable end-to-end on a production Windows PC, December 2026 cycle.

## 1. Functional completeness

- [ ] All P1 tasks VERIFIED or DONE (T-001 … T-022, T-024, T-025, T-027–T-033). P2 screens (T-023, T-026) at least CODE COMPLETE.
- [ ] November CSV import ran against the real files (T-003 unblocked by business).
- [ ] November baseline re-labelled with the production analyser (T-012).
- [ ] At least one December run completed end-to-end on every active AI (T-029).
- [ ] Analyser accuracy sampled and recorded against the baseline (T-030).

## 2. Defects

- [ ] No open critical-severity bugs in BUG_TRACKER.md.
- [ ] No open high-severity bugs.
- [ ] All medium/low bugs have an owner and target release noted.

## 3. Automated tests

- [ ] `.venv\Scripts\python -m pytest -q` passes (link TEST_REPORT.md entry: _____).
- [ ] `npx vitest run` passes (link TEST_REPORT.md entry: _____).
- [ ] `npm run build` clean (link TEST_REPORT.md entry: _____).
- [ ] Adapter tests re-run against fresh saved pages for each AI (T-006).

## 4. Data and migrations

- [ ] SQLite schema matches models.py; migrations applied on the target PC.
- [ ] Append-only listeners enforced on Response, Citation, ResponseLabel (regression tests still pass).
- [ ] November + December rows present with correct run_id / month.
- [ ] Settings / overrides rows migrate cleanly (replace semantics for overrides, not append).
- [ ] `data/` folder excluded from git; backup snapshot written before first production run.

## 5. Configuration and environment

- [ ] Server binds `127.0.0.1` only (REQ-NF3); confirmed via `netstat -ano | findstr 8765`.
- [ ] No secrets committed (`.env`, `credentials.json`, `data/*.db`, `data/browser-profile/`, `.claude/settings.local.json`).
- [ ] Ollama reachable at `127.0.0.1:11434`; model from `settings.llm.model` responds (`scripts\check-model.cmd`).
- [ ] `data/browser-profile/` created; per-AI logins deferred to user (RISK-001 / T-031).

## 6. Security and safety

- [ ] No paid APIs called without approval (REQ, CLAUDE.md).
- [ ] CAPTCHA / login flows never automated — blocked items record a status code only.
- [ ] Raw collected HTML never rendered in the UI (confirmed by code review).
- [ ] Model output never triggers actions (data-only).
- [ ] Dependency scan (`pip-audit`, `npm audit`) reviewed; high/critical vulns addressed or waived with reason.
- [ ] Legal confirmation recorded per AI (T-031) — which AIs are in-scope for automatic collection, which are assisted-only, which are off.

## 7. Install / deploy

- [ ] `scripts\setup.cmd` runs on a clean Windows 11 account (user profile, no admin).
- [ ] `scripts\start.cmd` launches the backend and opens the dashboard at http://127.0.0.1:8765/.
- [ ] `scripts\test.cmd` passes on the target PC.
- [ ] Playwright Chromium downloaded to the per-user cache; first "Ask now" opens a persistent Chrome at `data/browser-profile`.
- [ ] November import documented step-by-step (where the CSVs go, which script to run, expected output).

## 8. Rollback / recovery

- [ ] `data/sqlite.db` copied to a timestamped file before each run.
- [ ] Documented how to revert: stop the server, restore the DB file, restart.
- [ ] Published snapshots are frozen — restoring an older DB does not unpublish past reports.
- [ ] If a run was imported wrong: delete the Run row (cascades) rather than editing responses in place.

## 9. Documentation

- [ ] `README.md` describes what the app is, how to install, how to run the monthly cycle.
- [ ] `docs/reference/survey-spec.md` unchanged from the approved Japanese spec.
- [ ] `docs/ARCHITECTURE.md` up to date with the P5 frontend shell.
- [ ] `docs/CHANGELOG.md` has an entry for the release.
- [ ] Per-screen hand-off notes for the operator (how to run a month, label failures, publish).

## 10. Operational readiness

- [ ] User knows which AI accounts to sign in to in the persistent Chrome profile.
- [ ] Monthly schedule agreed (nominal: by the 20th of each month).
- [ ] First run has been rehearsed with the operator present.

## Readiness assessment

Decision: READY / READY WITH CONDITIONS / NOT READY

Reasons and conditions:

-
-
-

Sign-off:

- Technical: _____ · Date: _____
- Business: _____ · Date: _____
