# No report check reads the model an agent served

- **What.** On 2026-12-13 at 16:25 CST, briefs named Sonnet agents, but the test-author agents ran on Haiku (first seen 2026-12-16). On 2026-12-17 a coordinator session labelled record-writer and test-author runs "Sonnet" while their rows are Haiku. No report check reads the model that each named agent served, from its transcript.
- **Where.** `lint/check_agent_models.py` reads only the `model:` pins in agent and skill files. `merge/merge.py` has no served-model reader (a grep on main eb00ea941b). The open debt `review-record-model-not-served` covers review logs only. This debt and that one may share one transcript reader. Source: the 2026-12-13 event, and that grep.
- **Decision.** `agent-model-cap` (each role runs the model its row names; Sonnet is the ceiling).
- **Retire.** Not built. A report check reads each named agent's served model from its transcript and flags a row that names another model. Planned test file: `lint/test_served_model_report.py`. No runnable test file exists yet.

Seen: 2026-12-17 x2
