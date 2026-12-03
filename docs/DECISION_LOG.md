# Decision Log

| ID | Date | Decision | Reason | Alternatives considered | Approved by |
| --- | --- | --- | --- | --- | --- |
| D-001 | 2026-12-02 | Local single-PC web app: FastAPI + SQLite backend, React + Vite frontend | ~170 answers a month; one team; no server needed | Hosted SaaS, spreadsheet only | User (plan approval) |
| D-002 | 2026-12-02 | No paid API keys; API collectors out of scope | Budget; APIs don't match the logged-out consumer pages, and AI Overview / AI Mode have no API | OpenAI, Perplexity Sonar, Gemini APIs | User |
| D-003 | 2026-12-02 | Collector behind one import format with three modes (assisted, agent, automatic), set per AI | Terms of service and bot checks may rule out automation for some AIs; the rest of the tool must not depend on it | Playwright only | User (after plan reviews) |
| D-004 | 2026-12-02 | Local LLM via Ollama for judgment labels, chosen by accuracy on hand-labelled November answers | Data stays on the PC; no API cost | Cloud LLM APIs, rules only | User |
| D-005 | 2026-12-02 | Runs and responses append-only; labels versioned per analysis run; corrections on natural keys; published reports frozen | Comparable history and reproducible reports | Overwriting rows | User (after plan reviews) |
| D-006 | 2026-12-02 | November re-labelled with the new analyser as the baseline | Avoids mixing method change with real change | Import November labels as-is | User (after plan reviews) |
| D-007 | 2026-12-02 | UI follows the approved mockup (Overview screen as reference) | Approved design | | User |
| D-008 | 2026-12-02 | Groups A and B asked twice by default; Wilson ranges and significance tests on every comparison | ~17 answers per AI per month is too few for single-attempt month-over-month claims | Single attempt, hard n cut-off | User (after plan reviews) |
| D-009 | 2026-12-02 | Added status code `not_collected_other` for imported rows whose 未取得 reason matches no specific code | Keeps unknown reasons honest instead of forcing them into a wrong code | Map to timeout | Claude (routine, within architecture) |
| D-010 | 2026-12-02 | UI components written in-repo with Tailwind in the shadcn/ui style instead of running the shadcn CLI | The CLI downloads from ui.shadcn.com at setup time; in-repo components keep setup offline and match the mockup tokens exactly | shadcn CLI | Claude (routine) |
| D-011 | 2026-12-02 | Adapters read pages from saved HTML (BeautifulSoup) and keep browser driving thin | Extraction can be tested offline and re-run on saved pages after a site change | Read the live DOM only | Claude (routine) |
| D-012 | 2026-12-02 | Local model: qwen2.5:7b via Ollama on CPU; rules do the countable work and the model only the judgement calls | The run PC has no GPU; qwen2.5, qwen2.5-coder and nomic-embed-text are installed, and qwen2.5 is the general model with usable Japanese | qwen3 14B (needs a GPU), cloud APIs (D-002) | User (no GPU) + Claude |

## D-013 · Collection is fully automatic (2026-12-03)
- **Decision (user):** no manual steps. One **Collect** button asks every active question in every AI, saves the answers, retries failures once, closes the run and analyses it. Hand-held capture, the agent-folder import and the Finish button are removed.
- **Consequence:** AI targets default to `allowed_modes = ["automatic"]` (old untouched `["assisted"]` defaults are upgraded at start-up). The per-AI switch in Settings still decides which AIs are asked.
- **Risk accepted by the user:** the AIs' terms may restrict automated use (RISK-001 / T-031 still open); logins and bot checks are recorded as "not collected", never bypassed.
