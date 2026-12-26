# Strict reads no fixed wait in a child repo

- **What.** The rule: No test or tool waits on a fixed sleep or a wall-clock bound (test-strategy-reset, point 2). A breach that passes today: A child bin/x.py with subprocess.run(["sleep","6"]), or an old child test with time.sleep(6). Another: deploy.ps1 with `while (!(Test-Path x)) { Start-Sleep 5 }`, or a poll loop in app/deploy.py. Another: scripts/wait.ps1 loops on `Start-Sleep -s 6`, or server/app.py loops on `time.sleep(6)`. Seen on 2026-12-26: home-912/tools/screen-check.sh:420 `sleep 3`; mailaudit-duo/scripts/screen-check.sh:344-345 `sleep 3`; degen-deploy/app/tests/seen.spec.ts:93 waitForTimeout(11_000); degen-deploy/app/tests/pull-refresh.spec.ts:169.
- **Where.** lint/find_time_pinned.py; decision test-strategy-reset; hand:waiter-loops (skills/compliance-check/probes.md:50); hand:waiter-loops; lint/compliance_probes.py sleep_hits.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs find_time_pinned --check over the child's whole tracked tree, with tool scripts and CI files in scope and the sleep-command spelling added. Also: Grep with `-i` over every tracked non-test code file. Also: Make sleep_hits read all code files, ignore case, and include waitForTimeout and setTimeout. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 1, 40, 79
