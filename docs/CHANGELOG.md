# Changelog

## 2026-12-02 (build session 2)
- Re-fixed BUG-003 regression: `scripts/start.cmd` had been simplified to `start "" http://...` before the server was ready; restored the wait-for-/health opener (now always-on inside `backend/__main__.py`, no `--open` flag) and the `.venv` existence check in `start.cmd`.
- Confirmed 67 pytest pass, unchanged from end of session 1. T-013 and BUG-015 fixes reported from the other machine are not yet on `origin/feature/p3-analysis`; nothing pulled.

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
