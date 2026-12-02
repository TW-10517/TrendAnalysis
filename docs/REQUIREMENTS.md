# Requirements

Source: approved Build Plan and `reference/survey-spec.md`. Status of every item: approved 2026-12-02 unless marked "to confirm".

## Functional requirements

| ID | Requirement | Priority | Acceptance criteria (summary; detail in tasks) | Tasks |
| --- | --- | --- | --- | --- |
| REQ-F1 | Collect answers from 4 AIs (A1 ChatGPT, A3 AI Overview, A3b AI Mode, A4 Perplexity) in assisted, agent or automatic mode, chosen per AI | P1 | Each mode produces a valid import; blocked items get a status code; runs resume | T-004–T-007, T-020, T-028, T-029 |
| REQ-F2 | One import format (responses, citations, manifest, screenshots, raw HTML) | P1 | Schemas documented and validated; invalid imports rejected whole | T-003–T-006 |
| REQ-F3 | Manage questions: add, edit (new version with reason), minor fix, retire, reorder, tags, sets, CSV import/export | P1 | Every text change creates a version; comparable-only filter honours versions | T-002, T-021 |
| REQ-F4 | Detect every brand, normalise aliases, rank recommended items, queue unknown brands | P1 | Tested on Japanese edge cases; unknown brands need approval | T-008, T-028 |
| REQ-F5 | Label every answer with all spec fields: scores (GALLERIA, own-group), interpretation, reasons, specs, own-domain citation, sentiment, misinformation, raytrek rules | P1 | Every field stored per analysis run | T-009, T-010 |
| REQ-F6 | Compute all spec KPIs with denominators, Wilson ranges and significance flags | P1 | See KPI list below | T-011, T-025 |
| REQ-F7 | Cited-site survey: canonical URLs, page checks, affiliate detection, two category fields, contribution, next actions, consecutive months, review queue | P1 | Per spec section 引用元サイトの調査 | T-013, T-024 |
| REQ-F8 | Keep every month; runs and responses append-only | P1 | No update/delete path for collected data | T-002 |
| REQ-F9 | Human corrections on natural keys, surviving re-labelling | P1 | Tested across a re-label | T-015, T-022 |
| REQ-F10 | Publish freezes a report's numbers | P1 | Later corrections never change a published report | T-015 |
| REQ-F11 | November 2026 survey imported and re-labelled as baseline; original labels kept for calibration | P1 | Counts match source; agreement reported | T-003, T-012 |
| REQ-F12 | Dashboard screens as in the mockup sidebar, all sharing global filters | P1 | 11 screens; filters in the URL | T-014, T-018–T-028 |
| REQ-F13 | Export any table (CSV, Excel, copy), raw data in spec layouts, monthly ZIP | P1 | UTF-8 BOM, quoting, Excel cell limit handled | T-016 |
| REQ-F14 | Monthly report with the 12 checklist items, PDF and PPTX, from the published snapshot | P2 | All items present | T-017, T-027 |

### KPIs (REQ-F6)

All on groups A and B; group C is qualitative. `not_shown` and all not-collected statuses are excluded from denominators. Every rate shows n and a Wilson 95% range.

| KPI | Numerator ÷ denominator |
| --- | --- |
| Mention rate | Answers mentioning GALLERIA ÷ collected answers (overall, per AI, per group) |
| Own-group mention rate | Answers mentioning GALLERIA, THIRDWAVE, Dospara or raytrek ÷ collected answers |
| First-place rate | Answers where GALLERIA scores 3 ÷ collected answers |
| Average score | Mean GALLERIA score per AI and group |
| GPU reading of big words | Group A answers read as GPU or both ÷ group A collected answers, per AI |
| Mention rate when read as GPU | Group A GPU-read answers mentioning GALLERIA ÷ group A GPU-read answers |
| Share of voice | Own-brand mentions ÷ all brand mentions, per competitor |
| Own-domain citation rate | Answers citing dospara.co.jp or galleria.net ÷ answers with any citation |
| Cited but not named | Answers citing own domains without naming GALLERIA, per AI |
| Top 10 cited domains | By category: own / competitor / third-party |
| AI Overview display rate | Questions with an overview ÷ questions asked (A3 only) |
| Spec match | Share of AI-recommended specs matching a GALLERIA main configuration |

## Non-functional requirements

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-NF1 | Runs locally on one Windows PC; no paid API keys | Setup works on a clean machine with the README |
| REQ-NF2 | Analyser accuracy | ≥ about 90% agreement with hand-labelled November answers on score and interpretation |
| REQ-NF3 | Security | Server on 127.0.0.1 only; no secrets in the repo; raw HTML never rendered; LLM output never triggers actions |
| REQ-NF4 | UI follows the mockup | Tokens, shell and components match the mockup |
| REQ-NF5 | Japanese text handled correctly | Full/half-width normalisation; exports open correctly in Excel |

## Business rules

| ID | Rule |
| --- | --- |
| BR-1 | Question wording follows the spec exactly; any change is a new version with a reason |
| BR-2 | Scores: 3 recommended first or called the top pick; 2 recommended in top 3; 1 fourth or lower or one candidate; 0 not mentioned; −1 negative mention, overriding the others |
| BR-3 | raytrek counts as own-group; an alert only when presented as a current brand |
| BR-4 | Contribution is a possible cause, never a proven one |
| BR-5 | No logins to the AI services; CAPTCHAs are never solved |

## Constraints

| ID | Constraint | Status |
| --- | --- | --- |
| REQ-C1 | Allowed collection modes per AI must be confirmed by legal before the first live run (OpenAI terms forbid automated extraction; google.com/robots.txt disallows /search; Perplexity terms unchecked) | to confirm |
| REQ-C2 | Automatic and agent runs need a logged-in desktop session | confirmed |
| REQ-C3 | Run PC has no GPU; the local model (qwen2.5 7B) runs on CPU, so analysis of a run is slower | confirmed 2026-12-02 |

## Open questions

- Which PC runs the tool, and does it have a suitable GPU?
- Who hand-labels 60–100 November answers for the accuracy check?
- Who owns the monthly run, review queues and publishing?
- Japanese-only UI, or Japanese and English?
