# A test stand-in must accept the calls the product makes

Question: how do we catch a test stand-in that cannot take a call the product makes?

## The ruling

Owner, 19:33 CST Nov 24 2026, typed in the consultant's chat: land now the guards for this mistake. The form (compare what callers pass; count what cannot be judged) is a consultant pick, not owner-typed.

Owner, 20:27 CST Nov 24 2026, typed in the consultant's chat, on option c of question QQ: "im a fan of this option".

Mistake it guards: on 2026-11-24, pull request 3861 added keyword `stdout_only` to `sh()` in `merge/merge.py`. Test stand-ins installed with `patch.object(merge, "sh", ...)` did not accept it. 112 tests raised TypeError. No check before CI saw it.

Harm: one CI run of the merge jobs (13,404 job-seconds on a like run), and a return to draft.

What it does: `check_standins` in `lint/check_standin_signatures.py` reads each paired test and product file with the Python `ast` module. It reports a stand-in that does not accept a keyword, or a positional count, that the product passes to the patched name. A stand-in with `**kwargs` accepts every keyword. Remedy on a finding: build the stand-in through the file's helper, or give it `**kwargs`.

It also reports a stand-in parameter with no default that a product call does not pass. One such call is enough. A call with `*args` or `**kwargs` is not read for this. When no product call names a function plainly, that function gives no such finding. Remedy on this finding: give the parameter a default. On 2026-12-23, `hooks/lease.py` stopped passing `timeout` to `_git`, and stand-ins in `hooks/test_lease.py` that still required it raised TypeError in CI's full suite.

Not judged: a form it cannot judge is counted in one `N stand-ins not judged` line, never skipped in silence. Those forms are starred targets, string targets, `patch.multiple`, `new_callable`, `**kwargs` dicts, plain assignment, and `setattr`.

State: the owner ruled the fix's form (20:27 CST Nov 24 2026): no guard refuses a whole local run of a large suite; this stand-in rule lands; the merge suite is measured whole against parallel cuts on the owner's Mac, and lane lint uses the faster; a session sets one check-in per long agent so a slow or silent agent is seen. Still true: its fixture suite runs in CI (`checks.yml` step "Stand-in signature fixture suite"). The check itself runs on the repo in CI, on a code change (`checks.yml` step "Stand-in signature check"), and in the ready checks (`merge.readyChecks` in `.github/stamp.json`).

Known gaps: the signature of a stand-in written inside a string body, or installed by assignment, is not read. `_refuse`, `_counted` and `_move` in `hooks/test_lease.py` are of that kind, so on the 2026-12-23 mistake the check would have shown only `fail_get_url`. Also notes `standin-union-ignores-reach`, `standin-count-holds-restores`, `standin-count-per-call`, `standin-mock-forms-uncounted`, `standin-allow-pins-missing`. Debt `standin-other-module-silent`.

Cost: at most one read and one parse of each paired test and product file, about 3 s on the whole repo (2.96 s real, measured 2026-11-24; 6.5 s of CPU on a busy Mac, 2026-12-23). It runs in CI, in the ready checks, and when a session runs it. The check starts no process of its own and writes no file.

Kind: process
Home: lint/check_standin_signatures.py
Check: `lint/test_standin_signatures.py`, classes such as `KeywordTests`, `PositionalTests` and `SpellingTests`.
