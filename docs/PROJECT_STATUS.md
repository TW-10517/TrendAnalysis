# Project Status

As of: 2026-12-03 (build session 3) · Current phase: P5 Frontend (in progress)

## Summary

| Measure | Value |
| --- | --- |
| Verified completion | 3% (1 of 32 tasks VERIFIED or DONE) |
| Implemented, not yet verified | 5 tasks (T-001, T-004, T-006 TESTING; T-005, T-007 CODE COMPLETE) |
| Blocked | 1 task (T-003: November CSV files needed) |
| Phase gates | P1 CONDITIONAL PASS, P2 CONDITIONAL PASS, P3–P6 not reviewed |
| Open bugs (critical / high / other) | 0 / 0 / 0 |
| Last test run | 2026-12-03 (session 3): pytest 191 passed, vitest 67 passed, build clean |

Implemented is not verified: most P1–P2 code is tested in the development workspace with sample data and a fake browser, and still needs the checks on the Windows PC and live AI pages listed below.

## Completed (verified)

- T-002 Database schema and seed data

## In progress

| Task | Status | What is left |
| --- | --- | --- |
| T-001 Project setup | TESTING | Run scripts\setup.cmd, start.cmd and test.cmd on the Windows PC |
| T-004 Assisted capture | TESTING | Try one capture with the real browser on the PC |
| T-005 Agent-run import | CODE COMPLETE | Import one real agent run |
| T-006 Automatic adapters | TESTING | Live selector check (T-029), after the legal answer |
| T-007 Run controller | CODE COMPLETE | Progress endpoint in T-014 |

## Blocked

| Task | Blocked by | Action needed |
| --- | --- | --- |
| T-003 November import | November CSV files not available | Provide the November results CSV and 引用元ログ.csv |

## Top risks

RISK-001 terms of service (legal answer pending), RISK-002 bot checks, RISK-005 local model accuracy.

## Next recommended actions

1. **Live check of T-033 "Ask now" on the PC**: open http://127.0.0.1:8765/ask, pick one AI, click Check. First click spins up Playwright and opens a persistent Chrome at `data/browser-profile` — you log in once (optional per AI). Legal risk per AI (RISK-001 / T-031) is on you until T-031 lands.
2. P5 frontend: **all screens CODE COMPLETE** — T-018 shell, T-019 Overview, T-020 Run survey, T-021 Questions, T-022 Response explorer, T-023 Heatmap, T-024 Citations/Sites, T-025 Compare months, T-026 Competitors, T-027 Reports, T-028 Settings, T-033 Ask now. Overview + Compare + Heatmap + Competitors still need November CSVs (T-003) to show real numbers.
2. Business: provide the November CSV files (unblocks T-003 and the T-012 re-label baseline); start T-031 (legal).
3. Once CSVs land: T-012 re-label November as baseline, then T-030 analyser accuracy check.
