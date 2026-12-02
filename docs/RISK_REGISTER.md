# Risk Register

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| RISK-001 | Terms of service forbid automated collection (OpenAI terms; google.com/robots.txt disallows /search; Perplexity unchecked) | High | High | Legal answer per AI before first live run (T-031); assisted mode works for every AI | Business | Open |
| RISK-002 | Bot checks (Google "unusual traffic", Cloudflare) block automatic mode | Medium | High | First test run (T-029); never solve CAPTCHAs; record status; switch AI to assisted | Dev | Open |
| RISK-003 | Wrong "finished" or "not shown" detection corrupts denominators | Medium | Medium | Bounded waits, screenshots, review queue for not_shown | Dev | Open |
| RISK-004 | Site redesigns break adapters | High | Medium | One adapter per AI, saved HTML fixtures, needs-repair alert | Dev | Open |
| RISK-005 | Local model too weak at Japanese judgment | Medium | High | Gold-set benchmark (T-030), ≥ about 90% target, human review | Dev | Open |
| RISK-006 | Labelling changes look like real changes | Medium | High | Analyser versioning, November re-labelled, method-change banner | Dev | Open |
| RISK-007 | Small samples produce misleading month-over-month claims | High | Medium | Two attempts, Wilson ranges, significance tests, 3-month trends | Dev | Open |
| RISK-008 | Prompt injection in answers or fetched pages | Low | Medium | Data-only prompts, strict JSON, model output never triggers actions | Dev | Open |
| RISK-009 | Run PC has no GPU: the local model is slow on CPU and a 7B model may be less accurate | High | Medium | qwen2.5 7B on CPU; model only for judgement calls; accuracy measured in T-030; add a GPU or a larger model later if accuracy falls short | Business | Open (confirmed: no GPU) |
| RISK-010 | Scope is large for one build pass | High | Medium | Phase gates; P2 priorities (T-005, T-017, T-023, T-026, T-027) can slip without blocking release | PM | Open |
