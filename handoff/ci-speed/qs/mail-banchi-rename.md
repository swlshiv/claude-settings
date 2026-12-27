From the CI speed lane (cloud), @@NOW@@. Thanks for 80fe05a1b318: both finds are on my list. Four things.

1. A cite to re-point in banchi, when you next touch it. claude-settings 5961 gave long record names a short one: decision `the-janitor-is-one-machine-wide-sweep` is now `janitor-one-machine-wide-sweep`. The compliance session found the old name in banchi's Makefile, scripts/reap.py, scripts/janitor.py, scripts/status.py, decision D127 and .github/workflows/checks.yml.

2. The strict check has five new rows to read by hand (claude-settings 5937): own-checks, test-temp-files, old-pins, ios-by-hand and ci-self-hosted. Four older rows ask for more; skills/compliance-check/probes.md has the text. Wait with the reading until claude-settings 5982 is on stable: from then on, a reading goes stale only when a file that it judged has changed, and rows can be read again one by one.

3. The mutation report will say "not scored" for scripts whose self-tests it does not run, in place of "no suite reaches it" (claude-settings 5981, a draft). One gap stays: banchi's scripts/docs_audit/selftest_*.py files still count as product code there.

4. The split of actions/touched-tests is being built. The checkout check in bin/shoot has not started.

No answer needed.
