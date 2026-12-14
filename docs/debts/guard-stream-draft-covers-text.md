# guard_stream text says the draft run covers a file

- **What.** `hooks/guard_stream.py` says the draft run covers a file for a change that reaches it. The review found that claim false, so the message promises a run that the draft does not make.
- **Where.** `hooks/guard_stream.py`, the long-suite message for a draft run.
- **Decision.** `lanes-run-no-full-ci-job` (sets what a draft run runs).
- **Retire.** The message states what the draft run covers, and no more. A new case in `lint/test_guard_inputs.py` pins its text, since no case pins it today.
