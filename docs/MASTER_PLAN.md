# Master Plan

Approved plan: AI Recommendation Monitor — Build Plan (https://claude.ai/artifact/JnFD4hJ2f79guS7h8GKg3q), approved 2026-12-02. UI: https://claude.ai/artifact/VJfpft6PjH2Tjc3ZrnPhc5

## Purpose and users

Thirdwave's marketing team measures, every month, how often and how strongly generative AIs recommend GALLERIA PCs to people looking for a PC for AI work, which sites the AIs rely on, and what to change. Users: marketing team members running the survey and reviewing labels; management reading the monthly report.

## Scope

**In scope**: collector (assisted, agent, automatic) behind one import format; analysis of every spec field; cited-site survey; append-only monthly history with frozen published reports; the 11 dashboard screens in the mockup; CSV, Excel, ZIP, PDF and PPTX exports.

**Out of scope**: paid API collectors, scheduled runs, multi-user logins.

## Phases

Built in one continuous pass, phase by phase; each phase ends with a gate decision.

| Phase | Goal | Tasks | Gate criteria |
| --- | --- | --- | --- |
| P1 Foundation | Repository, database, import format, November loaded | T-001–T-003 | App starts; schema migrates on an empty DB; November counts match source; tests pass |
| P2 Collection | Answers can be collected in every mode | T-004–T-007 | Each mode produces a valid import; resume works; adapter tests pass on fixtures |
| P3 Analysis | Every spec field, KPIs and the site survey | T-008–T-013 | Unit tests pass; November re-labelled; KPIs computed with ranges |
| P4 API and export | Data served with filters; corrections, snapshots, exports | T-014–T-017 | API tests pass; correction survives re-label; published report unchanged by later edits; exports open in Excel |
| P5 Frontend | All screens from the mockup | T-018–T-028 | Each screen meets its criteria with real data; matches the mockup |
| P6 Verification and release | Proven on the real PC with real AIs | T-029–T-032 | Test run recorded; accuracy ≥ about 90%; legal answer recorded; release checklist decision |

T-031 (legal) is owned by the business and runs in parallel from the start; it gates the first live run, not the build.

## Phase gate decisions

| Phase | Date | Decision (PASS / CONDITIONAL PASS / FAIL) | Conditions or reasons |
| --- | --- | --- | --- |
| P1 | 2026-12-02 | CONDITIONAL PASS | App, schema, seed and importer verified (18 tests). Conditions: run scripts\\setup.cmd and start.cmd on the Windows PC; import the real November CSVs (T-003 blocked on the files). |
| P2 | 2026-12-02 | CONDITIONAL PASS | All modes write a valid import; resume and finish verified (31 tests). Conditions: adapters only tested on synthetic pages; live selectors confirmed in T-029 after the legal answer. |
| P3 | | not reviewed | |
| P4 | | not reviewed | |
| P5 | | not reviewed | |
| P6 | | not reviewed | |
