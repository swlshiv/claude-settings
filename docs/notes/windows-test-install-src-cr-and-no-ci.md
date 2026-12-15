# Windows gaps found while fixing guardset4/7/8

- `routecopy_verdict` in `hooks/test_install_src.sh` (fed by `got=$(... 2>&1)`) likely keeps a trailing CR on Windows, so routecopy1 and routecopy1c go red there. Shown by a probe; not measured on main's tip. No CI job runs routecopy on Windows.
- No CI job runs guardset4, 7 or 8 on Windows: the Windows job runs only caseF1 and caseG1 (`.github/workflows/checks.yml`). The CRLF fix is proven locally only.
- The steps that run `lint/check_unknown_reads_contract.py` have no step cap and do not run through `bin/verdict`; a hang runs to the job cap (75 min on checks).

Source: round 1 review of PR 4883, 2026-12-15 (findings F5, F6, F7).
