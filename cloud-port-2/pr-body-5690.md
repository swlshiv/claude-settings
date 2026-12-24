## Summary

The guards that judge a lane start took its step, topic and repo from session tags. Session tags are being retired everywhere (roadmap step `session-tags-retired-readers-rest`; owner, 16:04 CST Dec 12, 2026: "I said everywhere"). A tag was a second copy of what the start already says, so one rule (`lane-repo-tag`) existed only to compare the copies.

The guards now read what the lane itself reads:

- A `create_session` call is a lane start when a line of its prompt opens `Lane brief:`.
- The step and the topic come from that line. The topic must be one slug, then a period or the line's end. The repo comes from `source_url`.
- Rule `lane-repo-tag` is deleted.

**No longer refused**

- A start with lane tags and no `Lane brief:` line. It is not a lane start.
- A `source_url` that names another repo than the checkout's.
- A tag that is missing or disagrees with the brief, and a second step or repo tag.
- A send to a session the sender created with no tags and no brief line, and to an archived one whose tags name no repo of the sender's.
- For a session that was started by tags alone and holds no step lease: a second start on its step, unless the step has an open lane pull request. When its record holds no tags either: closing it while a branch under its step's name, which its record does not name, has an open pull request or is ahead with no pull request.

**Newly refused**

- A `Lane brief:` line that is not the first line after a Grant line. A quoted or fenced one counts too.
- A brief line that names no step or no topic, whatever the tags say.
- A start whose `source_url` gives no GitHub owner and name, as unknown to the duplicate-step guard.
- A brief to a session that was started by tags alone and holds no step lease, because nothing shows its work.
- A brief for a second step that only a tag of the start named, when that step has an open lane pull request or another session this transcript started on it, or when the start named no topic.

`bin/lane-start` now passes its checkout to the guard on every call, so its own check judges what the real call will meet. It exits 2 on a `--repo` that is not exactly `owner/name`.

**Left for later pull requests.** The start helper still writes tags. The archive guard still reads the tags of a session's record, though no longer those of a start call. The report guard and the load brake still read tags. The plan `step-lease-readers` lists what is left.

It replaces #5685 (the same change). That branch holds one commit whose test note CI refuses, and pushed history is not rewritten. Its two review rounds failed on record wording, test gaps and the helper's `--repo` check, all fixed here. Round 3 found that a topic of two words was read as its first word; that is fixed too.

It holds the commits of #5672 (a second lane on one step is caught by leases and start calls) and of #5594 (the archive guard judges an untagged session by its work), and merges after both.

Session: https://claude.ai/code/session_01CTP6d6JHompqmqqNEe4hCR

## Test plan

- Guard families for lane starts, lane topics, duplicate steps, rosters and checkouts: pass.
- Fourteen new mutants of the start readers are each killed. Mutant anchors: pass.
- `check_red_run.py`: passes. The two `origin_slug` pins pass on the old code; each turns red under its mutant row.
- `hooks/test_checks_never_raise.py` and `hooks/test_stall_watch_stop.py` were not run locally. This run proves them.

Rules checked: agent-model-cap — no change
Rules checked: session-tiers — no change

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01CTP6d6JHompqmqqNEe4hCR
