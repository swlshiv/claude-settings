# guard_stream text says the draft run's guard shards

- **What.** A string in `hooks/guard_stream.py` about draft guard shards is now false. The review found it false after the draft-run change in PR 4809 (draft runs edited tests).
- **Where.** `hooks/guard_stream.py`, the string that names the draft run's guard shards.
- **Decision.** `lanes-run-no-full-ci-job` (sets what a draft run runs).
- **Retire.** The string is corrected. A new case in `lint/test_guard_inputs.py` pins its text, since no case pins it today.
