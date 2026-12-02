# Two glossary symlink cases fail on Windows

- **What.** Two cases in `lint/test_check_glossary.py` class `UncommittedTests` fail on Windows with `core.symlinks=false`. The status shows ` M` where the fixture expects ` T`.
- **Where.** `lint/test_check_glossary.py`, class `UncommittedTests` (line 915).
- **Decision.** None names this gap.
- **Retire.** Closes when both cases pass in a Windows run with `core.symlinks=false`.
