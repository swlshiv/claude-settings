# A session cannot read a peer's tags

**What.** A session cannot find a peer by tag with the session tools. In a Claude Desktop session on this Mac, `list_sessions` rows show no tags, and `list_sessions` has no tag filter. `get_session` on the triage session (`local_0103ac24-c4b3-41b1-a738-dbeed00fec6b`) shows no tags either. Lane waiting-page measured both at 2026-12-11 15:15 and 15:43 CST. The coordinator brief of 2026-12-11 15:12 CST said: "find the writer with list_sessions tagged cs-repo:swlshiv/claude-settings". That lookup cannot match here. The only working lookup is the standing-sessions roster printed at session start. Harm: a lane that follows the brief cannot find the page writer by tag. Its only route is an id copied from the roster. The decision texts imply a tag read, and that read returns nothing here.

**Where.** Rules and briefs that name a session by tag: `cs-repo:<owner>/<name>`, `cs-build:triage`, `cs-build:coordinator` and `cs-step:<slug>`. They sit in decision `session-tiers` (line 56, the triage tag read; line 216, the tags each coordinator sets; lines 280-281, the live-coordinator check; line 106, the coordinator scan), decision `relayed-grant-read-from-page` (the dead-receiver read, which finds a lane by its `cs-step` tag) and note `pr-lane-from-cs-step-tag` (a fix that finds a PR's lane by its tag). Code that reads tags from a `get_session` or `list_sessions` result: `_own_proved_tags` in `hooks/guard_merge.py` (line 3166), `_own_get_session_tags` in the same file (line 2500), and `sessions_seen` in `hooks/own_session.py` (line 376). `_own_role_proved` in `hooks/guard_merge.py` (line 3218) reads no tag. It proves the triage role by lease. Pull request 3124 (closed, page writer found by its triage tag) and commit c3066c7a56 (page-writer tag cases) assumed a tag read. Neither fixes this gap. Lines are read on origin/main at a1174a78.

**Decision.** `session-tiers` (session roles and the tags a coordinator reads), and `brief-ids-in-roster` (a brief names a slug or a role, and the roster gives the id; its two roster sources, line 24; and a `list_sessions` row that carries a `tags` field, line 26, measured 2026-11-15). Decision `session-messages` says a doorbell picks its target by tags (line 113) and that a hook cannot read session tags (line 177).

**Measured.** Lane waiting-page, 2026-12-11 16:08 CST, in a Claude Desktop session on this Mac:
- No tag tool loads. `ToolSearch` for "set_session_tags tags session" returned none. The tool list has `set_session_title`, and no `set_session_tags`.
- The `list_sessions` tool's own description and parameters (`group`, `include_archived`, `limit`, `linked`) show no `tags` filter and no `tags` field.
- Peer report, from the Coordinator (16:15 CST Dec 11; not measured here): `start_session` has no tags field in this app. So the lane-start helper's tags (`cs-build:lane`, `cs-topic`, `cs-step`, `cs-repo`) cannot be set through it.

So the lines that name `set_session_tags`, a `tags` filter or `tags` rows describe a tool that session does not have. They are decision `session-tiers` (lines 56, 66, 104, 106, 216, 280-281), decision `brief-ids-in-roster` (line 26), `hooks/own_session.py` (line 176, the `set_session_tags` check, and line 376, `sessions_seen`) and `hooks/guard_merge.py` (line 3166, `_own_proved_tags`). Line 106 says the `tags` filter errored when tested 2026-11-12. The measured schema has no tags parameter at all.

**Transcripts, 2026-11-01 to 12-11 (measured 2026-12-11).** No tag tool call and no `tags` key in any `list_sessions` or `get_session` result scanned. The tag tools appear in the tool list of three sessions only (2026-11-10 twice, 2026-12-10 once), all from the cloud remote server. A Desktop `list_sessions` row carries `cwd`, `branch`, `prNumber`, `prState` and `title`. `name` and `startedBy` appear only on a session another session started. `get_session` adds `originCwd`, `worktreePath` and `parentSessionId`.

**Cloud, measured 2026-12-23 13:27 CST.** One cloud session, started from Desktop with the owner's yes (13:24 CST, page item 1301), read its own record and one list of 5 rows. The tool `set_session_tags` exists there. Its own `get_session` record has no `tags` field and no `parent_session_id`, and `external_metadata.current_branches` is filled. The 4 cloud rows have no `tags` field. One `bridge` row has a tag with the prefix `machine-id:`, so the list can show tags. No row shows `cs-build:`. The host puts text before the brief in the first message.

**Direction.** A tag read cannot be restored here. Desktop has no tag field or filter in any version seen (CLI 2.1.308 to 2.1.341, app 18.x to 19.9903.0). A store keyed by session id is a lease or the roster. The direction is: roles by lease; peers and lanes by the roster and the row fields. Session tags are removed everywhere (ruling `own-1163-tags-removed-everywhere`, owner, 16:04 CST Dec 12: "I said everywhere"). Plan `docs/plans/step-lease-readers.md` removes the readers.

**Ruling.** Owner, 2026-12-07 14:39 CST, relayed as a paraphrase (ruling `own-tags-retired-leases-only`): session tags are retired, a cloud concept; only leases remain. Owner, 2026-12-11 17:52 CST: approved that the ruling covers every session tag, not only the consultant's.

**Owner's hypothesis, unproven.** Owner, 16:07 CST Dec 11, typed in the waiting-page lane's chat: the tags may be only a relabeling of session names that never happened. The owner looked at the session list. The sessions are not in the tag label format. The roster shows titles such as "claude-settings Triage - C1". Those are session titles, not `cs-repo:` or `cs-build:` strings. This record does not prove or refute the hypothesis. It cannot say whether tags ever existed here.

**Unknown.** Stated as unknown, not as false:
- Whether the measurements in `brief-ids-in-roster` (line 26, 2026-11-15) and `session-tiers` (line 104, a lane's add and remove of tags, tested 2026-11-12) describe another app version or a tool set a lane had. The cause may be the tool version or the kind of session.
- Whether a session transcript shows tags.
- Which guards that read tags from `get_session` results ever see one.
- Whether a cloud session that was given a tag shows it. None seen was known to have one (see Cloud, measured).
- Desktop's result for a missing `tags` key (absent or `[]`).
- Desktop tool names for archive, trust and send, beyond `send_message`.

**Retire.** Done when either holds:
- A session reads a peer's tags with one call, and a test proves it.
- Every rule and brief that says "find by tag" names the roster lookup, and no text promises a tag read. A test proves the text.

No tag tool exists in the measured session, so the first route cannot be built now. The second route is the realistic one.

No runnable test file exists yet. Under decision `debt-close-runs-retire`, the close holds until one is added.
