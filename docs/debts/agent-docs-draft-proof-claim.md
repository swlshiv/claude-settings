# Agent docs say the draft run proves whole files

- **What.** `agents/builder.md` and `agents/test-author.md` still say the draft pull request's run proves the whole files. The draft run does not prove a file that the selector skips. A builder who reads the claim may trust a skipped file.
- **Where.** `agents/builder.md` and `agents/test-author.md`, the sentences on what the draft run proves.
- **Decision.** `lanes-run-no-full-ci-job` (sets what a draft run runs).
- **Retire.** The two sentences say what the draft run proves for each file. A new case in `lint/test_check_agent_models.py` pins the new wording, since no case pins it today.
