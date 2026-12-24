# Waiting page: return path, step-based (owner approved 17:58 CST Dec 6: "a) yes ... go")

Owner rulings: 17:36 receiver is roadmap-step based, lanes take the step, not a session id; page writer is not always a standing session (lease). 17:44 full gap (answers do not return to the asker; Triage matching by judgement is "chaos"). 17:58 approves the plan below.

## Design (refuter-revised; facts cited)
- Receiver = the item's `home`, a roadmap step (decision/debt/todo record when the repo has no roadmap). No new `receiver` field: a mail address ends with its session (hooks/mail.py:300-301) and a relayed question's mail header names the parent, not the lane (bin/mail:38; SKILL.md:264 "route from a lane to triage not built").
- Reader of an answer = whoever holds lease/triage at that wake (decision lease).
- `owner` stops being a stored session id; stored `lane`/`holdsLane` retire (0 of 63 items carry them).
- Delivery at the wake: the writer mails the lane that holds the step (step file `lane` id) with page URL, item id, act only (never answer text) and writes `receipts/<id>.delivered=[{addr,msg,at}]`. A new or retried lane gets the answer from the step note and its brief (skills/project-ops/scripts/brief_from_step.py:7-9; 475 of 518 rulings carry `step`).
- Enforcement in the roadmap build (skills/roadmap/build.py stalled_items :1795 exits 1 already): an answered item with no delivered receipt fails the build; one bounded git read confirms the msg id on refs/heads/mail.
- Write check: an open decision/task `set` must carry a `home` naming an existing step (cutoff date so rebuilds pass); the writer files the step first when none fits.
- Migration: writer sets `home` on the 9 open items and files the 2 missing steps. Closed items untouched.

## Slices (each its own PR; test-author red first, builder, reviewer on check/guard changes)
P1 records + home-step check (SKILL.md, decision questions-go-to-owner; stale_pages found_false_lines `home-not-step`; question_form rule beside stops_hit).
P2 delivery at wake + routing without lane/owner (stale_pages --unread, routed_answer, close-batch; page_grant --as-step).
P3 build.py enforcement row.
P4 page text (waits on lucidity merge).
Not doing: a `receiver` field, a step mail address (S4), a list_sessions sweep, migrating closed items, answer text by mail, picking the asker by judgement.
Q2 ruled (owner, 18:07 CST Dec 6, typed: "ok works", to option a): lucidity's filter shows "Step" reading `home`; "Asked by" and "Lane" filters are dropped. Home: this note until P4 files a decision edit to lucidity-design.
