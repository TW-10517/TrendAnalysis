# Architecture

Status: P1 and P2 implemented (see TASK_TRACKER.md); later phases designed.

## Overview

Everything runs on one Windows PC. Collector modes write one import format; analysis, storage and the dashboard only read that format, so a mode can be switched or dropped per AI without touching the rest.

Question bank → Run controller → Collector (assisted / agent / automatic) ⇄ AI services → Import folder → Analysis (rules + local LLM) → SQLite → API → Dashboard. The site survey reads citations from analysis and writes site observations.

## Components

| Component | Responsibility | Depends on |
| --- | --- | --- |
| backend/ | FastAPI app on 127.0.0.1, models, migrations, endpoints, exports | SQLite |
| collector/adapters | One Playwright adapter per AI | Chrome, dedicated user-data-dir |
| collector/assisted | Capture of a page opened by a person | Browser |
| collector/agent | Agent prompt variant and importer | Claude in Chrome |
| analysis/ | Brand extraction, labels, KPIs, site survey | Ollama (localhost) |
| frontend/ | React app following the mockup | backend API |

## Data model

| Table | One row per | Key fields |
| --- | --- | --- |
| runs | Survey run | month, collector mode per AI, question-set snapshot, status, per-AI start/end, collected/not-collected counts |
| questions / question_versions | Question and wording | id, group, tags; text, version, minor flag, change reason, valid from/to |
| question_set_snapshots | Versions used by a run | run, question version ids |
| ai_targets | AI | id (A1, A3, A3b, A4), name, kind |
| responses | AI × question × attempt | status, model name, web search used, text, screenshot and HTML paths, timestamp |
| analysis_runs | Labelling pass | rules, dictionary, model, prompt versions, date |
| response_labels | Answer × analysis run | interpretation, scores, reasons, specs, own-domain cited, sentiment, misinformation |
| brand_mentions | Brand × answer × analysis run | brand, rank, score, products, sentiment |
| citations | Cited source | order, site name, url_raw, url_canonical, placement, anchor, GALLERIA nearby, citation type, special status |
| sites / site_observations | URL; URL × run | operator; category + reason, affiliate network, GALLERIA listing, competitors, last updated, contribution, next action, priority, consecutive months |
| overrides | Human correction | natural key, field, new value, who, when |
| products | GALLERIA configuration | model, GPU, VRAM, RAM, price |
| brands | Dictionary entry | name, aliases, group, context rules |
| published_reports | Frozen report | run, analysis run, KPI values with n and ranges, filters, published by, date |

## Response status codes

`ok`, `not_shown`, `blocked_captcha`, `login_wall`, `rate_limited`, `timeout`, `parse_failed`, `not_collected_other` (imports only, D-009)

## Import format

Defined in `backend/importer.py` (pydantic models, format_version 1). A run folder holds `manifest.json` (RunManifest), `responses.jsonl` (ResponseRecord per line), optional `citations.jsonl` (CitationRecord), optional `calibration.jsonl` (original labels of imported surveys), and the `screenshots/` and `html/` files the responses reference. Every file is validated before anything is written; question text, if given, must equal the current question version. `python -m backend.november` converts the spec's CSV layouts into this format.

## APIs

To be listed in T-014 (one group per screen, shared filter parameters).

## External services

| Service | Used for | Notes |
| --- | --- | --- |
| ChatGPT, Google (AI Overview, AI Mode), Perplexity | Answers being measured | Logged out; modes per AI pending legal (REQ-C1) |
| Ollama | Local LLM | localhost only |
| Cited web pages | Site survey | Fetched as data only |

## Design tokens (from the mockup)

| Token | Value |
| --- | --- |
| Background | #F7F8FA |
| Surface | #FFFFFF, border #E4E7EC, radius 8px, no shadows |
| Text | #101828 / #475467 / #667085 |
| Accent | #0F766E, hover #115E59, tint #E6F4F2 |
| Brands | GALLERIA #0D9488, Mouse #2563EB, others #D0D5DD |
| Heatmap | 1st #0F766E, 2nd #5FBFB3, 3rd–4th #CDEBE7, none #F2F4F7 |
| Alerts | #B42318 on #FEF3F2 |
| Type | Inter (tabular numbers) + Noto Sans JP |

## Security

Server bound to 127.0.0.1; no secrets in the repository; raw HTML never rendered; LLM prompts treat answer text as data; model output never triggers actions; fetched pages never executed.

## Setup and run

See README.md: `scripts\setup.cmd` once, then `scripts\start.cmd` (http://127.0.0.1:8765). Tests: `scripts\test.cmd`.
