**Verdict: HOLDS WITH CHANGES (revise).** No premise fails on its outcome. Four citations are off, and two gaps plus one simpler route change Lane B's acts.

**Extra parts in my input.** The plan ends with a "Deviation" paragraph about its scratch copy and the rate-limited advisor. I judged the plan without it. The brief held only the task brief and the plan.

**Premises** (checked at origin/main 6ada05f809)
- P1 holds. REST shows #3231 open, draft, on `lane/one-owner-per-pr`.
- P2 holds. `_ready_push_pulls` is at hooks/guard_merge.py:614 (the plan says 616). The `body` field is at merge/merge.py:1497. The CI-off skip is at guard_merge.py:592.
- P3 holds. The env name is at hooks/override.py:177 and `remote_session_id` at :779-783. The decision says "Scope: the MCP create tool only" (docs/decisions/pr-create-session-link.md:10).
- P4 holds, but the cite is wrong. merge.py:1047 is the merge-lock push. Lane lint's main-merge push is `push_branch` at merge.py:4299 (defined at :2543). Heal pushes are at :5697 and :5976. The plan still holds because these run as subprocesses (guard_merge.py:554) and merge-tool segments are skipped (:586).
- P5 holds. REST shows #1166 links session_013NEJL19P… and #2366 links session_013NEJKzvB….
- P6 holds. Cites guard.py:7504, 8948 and 1485 match.
- P7: the conclusion holds and the count is wrong. I get 538 non-merge commits since Nov 23, not 230, with 0 trailers. The last trailer is on fde863fb0e. No repo code writes the trailer.
- P8 holds, at guard_merge.py:603 (the plan says 602).
- P9 holds. GLOSSARY.md:52 defines "owner" as the person. The step record exists on origin/roadmap.

**Gaps**
- G1. A session with no key must pass and read nothing. `own_session_link` returns False when no id is set (merge.py:8008-8012). The plan's rule refuses when the body "names another session's link and not this session's". So a local session pushing to a cloud-created PR is refused. Under Q1 option (c), that refuses almost every local push. Add "no key: pass, no read" to the allowed list and to the green controls.
- G2. Queue group 21, item 1, edits the same CI-off skip: it makes the ready guard stop firing in CI-off repos. Lane B moves the list read above that skip. Order the two lanes or merge them. The plan's risks never name group 21.
- G3. Incident shape is unknown. The old step says "triage's merge-main builder worked both" PRs (origin/roadmap step `one-owner-per-pr`). If that builder pushed through the merge tool, the guard exempts it, and the red test (a hand `git push`) does not replay the incident. The plan should say which shape it guards.
- Minor: `override.session_key()` under Q1 (a) cannot read a local id inside the merge tool CLI, because there is no hook payload there (merge.py:8010-8011 reads env only). The one home needs a payload argument, or the CLI side stays cloud-only.

**Simpler route**
- Put the session check inside `ready_push_hit`'s existing row loop (guard_merge.py:599-610). Apply the CI-off `continue` to the ready verdict only. That gives one function and one read, with no shared cache across two functions. With G1, CI-off repos pay the read only for sessions that have a key.
- It gives up a separate function per rule. The function then returns its rule name to the call at guard.py:6375-6377.

**Lane A (records)** needs no change.

Files: /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py, /Users/shivinate/Developer/claude-settings/merge/merge.py, /Users/shivinate/Developer/claude-settings/hooks/override.py, /Users/shivinate/Developer/claude-settings/docs/decisions/pr-create-session-link.md, /Users/shivinate/Developer/claude-settings-consultant-queue.md