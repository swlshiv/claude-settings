# Checks read one plain form of a page database call

## The ruling

Owner, 16:47 CST Dec 24, 2026: tool names in the checks "can keep chagning based on cloud/mac/windows/software/platform", so he asked for "some sort of shared helper concepts". Owner, 16:50 CST Dec 24, 2026 (ruling `own-tool-name-translator`), to the three-part design: "perfect, apprvoed".

- One translator turns every page database call, whatever its server or platform, into one plain form: write this document at this path. It is `as_artifact_data` in `lint/_transcript.py`. Every check reads only that form.
- A read (`db_get`, `db_list`, `db_query`) keeps its name and gains the page's `url` from its `slug`. A `db_get` also gains the `collection` and `doc_id` of its `path`. So a read-back counts (mail a8b56a477942, Dec 28, 2026). A read is never a write.
- `is_page_call` in `hooks/shared_names.py` says what a page database call is. One kind is a method named `db_<method>` on any MCP server, when the input carries a `slug` or the server is `claude-artifacts`. The other is the desktop's `ArtifactData`. For another server, the `slug` decides, not the server's name. So another server's `db_write` with no `slug` is never a page database call.
- Rule `page-call-unread` refuses a page database call that has an unknown method or an input that the checks cannot read. `page_call_problem` in `lint/_transcript.py` holds the shapes. It never refuses a known read or a call outside the family.
- Old transcripts are read, never refused: the Stop readers call the translator and never `page_call_problem`.

## Departs from the approved design: settings keep exact names

Part 1 of the design was a pattern in the hook settings. `settings.json` keeps exact names there, held equal to `PAGE_HOOK_TOOLS` by a test. The pattern lives in code, in `is_page_call`.

Reason: a pattern in a PreToolUse matcher makes the desktop app show the start-session card, even in Bypass mode and even when the pattern does not match that tool (decision `start-session-not-pretooluse`, owner test, 18:30 CST Dec 3, 2026). `test_every_pretooluse_matcher_is_a_plain_name_list` holds that line.

What covers the gap: a page write by a name that the settings do not list starts no check before the call. The Stop then refuses once, names the tool, and says the same write is owed again through `db_write` (rule `page-call-unlisted`, `lint/report_guard.py`). After a refusal, it also reads the calls made in the rewrite. It also checks a session that no owner typed in, such as a lane that only peers write to. A second send of the same documents by a listed name clears it. Add the name to `PAGE_HOOK_TOOLS` and to the settings to have it judged before the call.

## Mistake and harm

- Mistake: the page writer uses a page tool that the checks do not name. `db_write` and `db_write_files` each did it when they first appeared.
- Harm: an item reaches the owner's page with no check of its form, its writer or its question.

## Still not caught

- An unlisted name before the call: only the Stop sees it.
- An unlisted name that an agent calls: no Stop check reads an agent's transcript. Agent files withhold three MCP patterns only (decision `agent-no-remote-tools`), so another MCP name an agent calls meets rule `agent-mcp-kind`, not the Stop check.
- A page tool whose method has no `db_` prefix, or a call of a renamed server with no `slug`.
- A known method whose meaning changes while its shape stays.
- A page write by a shell, a browser or another client.
- A file that changes between the check and the server's read of it.
- A new read method is refused as unknown until its word joins `PAGE_DB_READS`: the hook cannot tell a new read from a new write.
- An override of `page-call-unread` on an unknown method also skips the model review of the item, because the translator has no form for it.

## Cost

No new hook, process, file, timer or model call. The settings list the same names, so each call starts the same hooks as before. Measured by hand and not pinned by a test (Dec 24, 2026, a cloud session, median of 15 guard runs per call), main then this change: `ArtifactData` get 146 and 146 ms, `db_write` 152 and 151 ms, `Bash` 133 and 133 ms.

Kind: build
Plan: docs/decisions/page-call-one-form.md#the-ruling (all)
