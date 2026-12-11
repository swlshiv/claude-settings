# A session cannot read a peer's tags

**What.** A session cannot find a peer by tag with the session tools. In a Claude Desktop session on this Mac, `list_sessions` rows show no tags, and `list_sessions` has no tag filter. `get_session` on the triage session (`local_0103ac24-c4b3-41b1-a738-dbeed00fec6b`) shows no tags either. Lane waiting-page measured both at 2026-12-11 15:15 and 15:43 CST. The coordinator brief of 2026-12-11 15:12 CST said: "find the writer with list_sessions tagged cs-repo:swlshiv/claude-settings". That lookup cannot match here. The only working lookup is the standing-sessions roster printed at session start. Harm: a lane that follows the brief cannot find the page writer by tag. Its only route is an id copied from the roster. The decision texts imply a tag read, and that read returns nothing here.

**Where.** Rules and briefs that name a session by tag: `cs-repo:<owner>/<name>`, `cs-build:triage`, `cs-build:coordinator`, `cs-build:batch-runner` and `cs-step:<slug>`. They sit in decision `session-tiers` (the coordinator scan, the live-coordinator check, and the tags each role sets), decision `relayed-grant-read-from-page` (the dead-receiver read, which finds a lane by its `cs-step` tag) and note `pr-lane-from-cs-step-tag` (a fix that finds a PR's lane by its tag). Code that reads tags from a `get_session` or `list_sessions` result: `_own_role_proved` in `hooks/guard_merge.py`, and `sessions_seen` in `hooks/own_session.py`. Pull request 3124 (closed, page writer found by its triage tag) and commit c3066c7a56 (page-writer tag cases) assumed a tag read. Neither fixes this gap.

**Decision.** `session-tiers` (session roles and the tags a coordinator reads), `brief-ids-in-roster` (a brief names a slug or a role, and the roster gives the id), and `session-messages` (the two roster sources, and the `tags` field that its `list_sessions` rows are said to carry).

**Unknown.** Stated as unknown, not as false:
- Whether another version of the session tools shows tags on `list_sessions` rows. `session-messages` says such rows carry a `tags` field (measured 2026-11-15). That conflicts with the 2026-12-11 measurement above. The cause may be the tool version or the kind of session.
- Whether the `set_session_tags` call named in `session-tiers` works here, and whether a session transcript shows tags.
- Which guards that read tags from `get_session` results ever see one.

**Retire.** Done when either holds:
- A session reads a peer's tags with one call, and a test proves it.
- Every rule and brief that says "find by tag" names the roster lookup, and no text promises a tag read. A test proves the text.

No runnable test file exists yet. Under decision `debt-close-runs-retire`, the close holds until one is added.
