# AI Recommendation Monitor

Local web app that runs the monthly survey of how generative AIs (ChatGPT, Google AI Overview, Google AI Mode, Perplexity) recommend GALLERIA PCs, labels every answer to the survey spec, keeps every month, and shows results, comparisons and exports in a dashboard.

Project records: `docs/` (start with `docs/PROJECT_STATUS.md`).

## Requirements

- Windows 10/11, Python 3.12, Node.js 20+
- Ollama with a Japanese-capable model for analysis (see Settings in the app)

## Setup (once)

```
scripts\setup.cmd
```

Creates `.venv`, installs Python and Node dependencies, installs Playwright's Chromium and builds the frontend.

## Run

```
scripts\start.cmd
```

Opens http://127.0.0.1:8765. The server only listens on this PC. Data is stored in `data\` (SQLite database and run folders).

Development mode (auto-reload, Vite on http://127.0.0.1:5173): `scripts\dev.cmd`

## Test

```
scripts\test.cmd
```

Runs the Python tests (pytest) and the frontend tests (Vitest).

## Import an earlier survey (spec CSV layout)

```
python -m backend.november results.csv 引用元ログ.csv data\imports\2026-11 --month 2026-11
```

then import the folder from Run survey → Import.
