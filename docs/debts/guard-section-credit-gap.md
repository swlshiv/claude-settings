# Guard section edits miss checks another section registers

- **What.** Editing a `tests/guard` section file does not run the check bodies it defines when another section file registers them. The review counted about 118 such checks. A draft leg can pass with those checks never run.
- **Where.** `.github/scripts/touched-tests.py`, the selection of the guard suite for edited section files (`GUARD_SECTIONS`). PR 4809 (draft runs edited tests) raised it.
- **Decision.** `lanes-run-no-full-ci-job` (sets what a draft run runs; this gap sits in that scope).
- **Retire.** A new case in `lint/test_touched_tests.py` edits one section file and shows that the checks another section file registers still run.
