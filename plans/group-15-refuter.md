HOLDS WITH CHANGES. In the prompt's terms this is `revise`: no premise in the plan's list fails outright, but item B rests on a premise the plan never states, and that premise fails. Two owner questions are not needed, and H misses part of the ruling.

The input had no extra parts: brief.md and group-15-plan.md only. All code reads are at 6ada05f809; origin/main has since moved to 42c8469fe7.

**Premises (P1 to P8)**
- P2, P3, P5, P6, P7 and P8 hold. P2: `skills/roadmap/build.py:1734` `laneless`, `:184-187`. P3: the two templates differ at line 18. P5: `red-job-not-in-glossary` and `sim-test-check-no-retry` exist in `docs/notes/`. P6: #3659 adds `hooks/guard.py` +61. P7: I count 281 doing or active steps whose `pr` is in the Nov 19 ledger, so 261 is plausible. P8: there is no `docs/decisions/notes-sightings-expiry.md`.
- P1 holds for the cloud copy (`lint/check_glossary.py:60`). "The PR conflicts with main" is unknown: REST returns `mergeable: null`.
- P4 holds. The plan's "act 4 of R42 not found" is half wrong: R42 exists at `docs/plans/restart-plan.md:747`. "Act 4" is still unknown.
- A cite is wrong. The "step status" row is at `GLOSSARY.md:99` (the file has 106 lines), not :241.

**B's unstated premise fails: that a stale live file can be worked around in code**
- The cause is a live file no one refreshes. Who reads live sessions is open owner item 894, `waiting/items/stale-drafts-sessions-source.json`, status open. The owner's note on it: "why cant it just use the live file". `build.py:1546-1548` holds the sessions registry for that answer.
- B's fallback skips the live-session read, which is half of the stalled-step test (`GLOSSARY.md:97`). `build.py:214` names the harm: "a false 'set to todo' resets a working lane's step".
- B keys on the step's `pr` field. The existing pull test (`lane_live`, `build.py:1722-1731`) matches the branch name, so B would make a second way to say "an open PR holds this step".
- Simpler route: triage refreshes `roadmap/live/live-work.json` (a manual job, about 21 list_sessions pages, per item 894). Main's `laneless` then prints "(set to todo)" for the 261 steps with no code change. Any code change waits for item 894 and reuses `lane_live`.

**Owner questions the rulings already answer**
- Q1 (widening wording): the Nov 6 ruling is in step `widening-rule-guideline`. The plan itself found nothing that supersedes it. Drop Q1 and run G now, in parallel.
- Q2 is mostly answered by `docs/decisions/standing-merge-grant.md:7`. It records "everyone merges" in any repo, with q_max, degen, home, ios-adblock and joyous held until a setup PR each. Re-point the record to that. Ask the owner only about the stable-branch half.

**Gaps**
- H(2), expiry: 861 of 1050 notes on main have no `Seen` field. With "a note with no Seen field stays", most of the backlog never expires, which defeats the ruling's goal (the backlog shrinks). Use the file's git date as a fallback, or ask the owner.
- H(3): ruling (b) also asked for a fifth pace number, "debts opened vs closed". `--debt-flow` (`lint/check_record_slugs.py:34`) has no caller, and main's CLAUDE.md still says "gives four pace numbers". The plan wires only `--next-debt`.
- A: copying `bin/merge:18-25` `find()` would make a second home for that logic. Name a shared home, or state why there are two.

**Simpler route for A**
- Every caller on main runs the check in place: `.github/workflows/checks.yml:627`, `agents/record-writer.md:25`, `hooks/test_reply_judge.py:2164`. The plan itself rates A low value.
- Close #3470 and set the step to done, with one note file. This gives up only the hypothetical case of running the check from the cloud's installed copy.

**C**
- Template line 18 cites two claude-settings decisions, `debt-close-runs-retire` and `silent-undo-check-design`. The child repos' copy may leave that line out on purpose. Whether it does is unknown.
- Either the byte-equal check or the delete-the-copy route puts that line in every adopting repo. The lane should state whether that is wanted.

Files: `/Users/shivinate/Developer/claude-settings-group-plans/group-15-plan.md`, `/Users/shivinate/Developer/claude-settings/skills/roadmap/build.py`, `/Users/shivinate/Developer/claude-settings/lint/check_record_slugs.py`, `/Users/shivinate/Developer/claude-settings/docs/decisions/standing-merge-grant.md`