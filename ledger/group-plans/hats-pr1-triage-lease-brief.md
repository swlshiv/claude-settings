# Brief: hats PR 1, the triage lease proves the roadmap push and the page writer

Branch: `hats-triage-lease-proof` (new, from origin/main). One draft PR. Sheet items N14 (core)
and N9. Owner order: 19:24 CST Dec 3, 2026, "tell it to land this with its own subagents if all
of its lanes are busy right now" (land the hats code).

Plan: `ledger/group-plans/hats-code-build-plan.md` (section "PR 1"). Refuter: REVISE, in
`ledger/group-plans/hats-code-build-plan-refuter.md`; its changes for PR 1 are folded in below.
Both files sit under C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\.

## The defect on main

A local session cannot take the triage hat mid-session: the guard proves triage only by a cloud
tag or a role file written at launch (hooks/guard_merge.py `_own_role_proved`, about :2958-2973).
The lease tool is built (hooks/lease.py: `holder_id` :83, `holds` :208, `take` :291, `lift` :357;
decision `lease`) and nothing reads it as proof. Both callers in lint/report_guard.py (about
:1844 and :4010) pass no session id, so a local session never proves the page writer or the
triage hold.

## The change

1. hooks/guard_merge.py `_own_role_proved`: for triage, also pass when
   `lease.holds(root, "origin", "triage", <id>)` is true. The id is the hook payload's session
   id, the same one `local_session_id` (about :2437) uses, compared with the stored holder.
2. `RECORD_REASON` (about :2904): replace the cloud-only steer with: take the hat with
   `~/.claude/bin/lease take triage`; when it is held, `lease show triage` names the holder to
   send the work to. A refusal's printed remedy never names the forbidden target (rule
   `git-remedy-never-names-target`).
3. lint/report_guard.py, both callers: pass the session id and cwd so a lease holder proves the
   page writer and the triage hold.
4. The cloud tag proof and the role-file proof STAY. Delete nothing.
5. Records, rewritten in place: decision `session-tiers` (the "Not built" lines this builds, and
   one new line "How a session takes a hat": `lease take <hat>`, no relaunch, no tag); decision
   `lease` (Built / Not built lines); the GLOSSARY triage row if it names the proof; the State
   line of debt `local-triage-tier-proof`.

Add NOTHING else. Not in this PR: any guard on `lease lift`, any merge-role change, any deletion
of the role file, any change to the idle-lanes notice.

## Verdicts that move

| Act | main | new |
|---|---|---|
| Local push to the record branch by a triage-lease holder with no role file | refuse | allow |
| Cloud push to the record branch by a triage-lease holder with no triage tag | refuse | allow |
| Push to the record branch, lease held by another, free, or unreadable | refuse | refuse, rule name `roadmap-one-writer`, remedy names `lease take` |
| Role-file triage session, or cloud tag, no lease | allow | allow |
| Local Stop: page-writer test and triage hold, for the holder | never proved | proved |

## Red cases first (test author; red on origin/main)

Prior test: extend the existing cases, do not start a new file where one covers the behaviour:
tests/guard/s13410-local-role.py (local role proof), the `roadmap-one-writer` cases in the guard
tests (find them by that rule name), hooks/test_lease.py (the lease tool), and the report guard's
page-writer cases in lint/ (find them by the two callers above). Use a real bare remote as the
fixture, as hooks/test_lease.py does.

(a) local session, no role file, holds `lease/triage`, pushes to the record branch: allowed.
(b) another session holds it: refused, rule name `roadmap-one-writer`.
(c) the lease is free: refused. (d) the remote is unreadable: refused (a failed read is never a pass).
(e) control: a role-file triage session still passes. (f) a cloud holder with no tag passes.
(g) the page writer and the triage hold are proved for a local holder (report guard).
(h) an agent of the holder pushes to the record branch: write the case to what decision
    `session-tiers` says (the holder's agents work under the lease). If the id an agent's hook
    payload carries cannot be learned from the code, do not guess: report it as unknown with the
    measurement step that would settle it.
(i) the refusal text for (b), (c), (d) carries `lease take` and does not name the record branch
    as a thing to push to.

Failure classes (rule `outcomes-tests-are-statements`): a test on main that expects exactly the
old cloud-only steer text is stale under this order; re-point it, red then green. Any other red
is a defect to fix, not a test to weaken.

## Limits

- Do not touch: decision `test-practices`, rule `roles-each-layer-proves-once`, the spawn guard's
  brief checks (the Mac parent lands branch tests-extend-first there); the session-start guard
  matcher line in settings.json; merge/merge.py; hooks/guard.py `main()` and git_reads.py
  (PR 4245).
- Cost line: up to 4 git starts and a 10 s budget, only on a push that reaches the record branch.
  State it in the record and pin it in a test.
- Never run the whole `cheap-lints` or a whole heavy suite (hooks/test_guard.py whole included).
  Run the touched case files only, through `verdict`.
- Public repo: no secrets or personal data.

## Done

Test author: the new cases red on origin/main, recorded in the commit trailer; old cases in the
touched files still pass. Builder: all of them green; `check_ruling_kind` and the rules-and-records
check pass on the changed records. Report in 15 lines or fewer: commits, verdict lines, each
unknown.
