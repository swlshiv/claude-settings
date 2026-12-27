**Point: build nothing for another platform now. Write one section, "Off Claude", in `docs/decisions/tool-names-one-table.md`, because nothing built today can be tested and the owner already deleted one unused Codex setup because its copies drift.**

Read at origin/main 523ffa00e3 and origin/roadmap. Product pages were saved on 2026-12-26 CST. I fetched one more, the Codex import page, the same day.

## Premises

| Premise | Mark | Verdict and source |
|---|---|---|
| Nothing can be tested off Claude today | read | Holds. Brief, Limits. |
| He wants his features to carry over | read | Holds. Ruling `portable-own-features` on the record branch. It has no home on main; the new section gives it one. |
| Porting early is worth it | read | **Fails.** He tapped option a on page item 214 (Nov 4, 2026): "Delete all of banchi's Codex setup". The gain he picked: "No guard or link for a tool you never run; nothing to drift." |
| We must write converters for rules, skills and agents | read | **Fails for two of three.** Codex imports instructions, settings, skills, subagents and hooks from Claude Code (learn.chatgpt.com/docs/import.md). Antigravity imports `~/.claude/CLAUDE.md`, skills and agents, but not settings hooks or permissions (antigravity.google/docs/migration/claude-code/). OpenCode reads `CLAUDE.md` and `~/.claude/skills` directly (opencode.ai/docs/instructions.md, skills.md). |
| A guard's refusal is tied to Claude | read | **Fails in part.** Codex uses the same stdin fields and the same `permissionDecision: "deny"` (Codex hooks.md). `guard.py` reads `tool_name` and `tool_input.command` (`hooks/guard.py:2300`, `:2224`) and prints that shape (`hooks/guard_core.py:2562`). Not run on Codex. |
| `lint/_transcript.py` is the shared reader, and some hooks read the record on their own | read | Holds. Most of the separate readers I opened ask a different question (one line, newest first, a byte offset), so they are not copies. The true copy is `hooks/decision_watch.py:182`. |
| Judge checks have one model caller | read | Holds. `invoke_model` (`hooks/decision_watch.py:963`) runs `claude -p` (`:1054`), and `docs/map/homes.md:15` lists it. The survey's "2 sites" for the `claude` command left out hooks. |
| 12 hook events, 60 handlers, all commands | measured | Holds. Parsed from `settings.json`. |
| How many guard rules are plain | - | Unknown: the survey gives 34 to 112. The plan does not lean on it. |

## The parts

| Part | Works with no Claude today | Tied by | Codex | OpenCode | Antigravity |
|---|---|---|---|---|---|
| Rules text | Yes. `AGENTS.md` links to `CLAUDE.md` (18,947 bytes) | The global file, which may hold only an `@path` import; `.claude/CLAUDE.md`; `.claude/rules` | `AGENTS.md`, 32 KiB in total | `AGENTS.md`, else `CLAUDE.md`. `@path` import: unknown | `AGENTS.md`. It ignores a workspace `CLAUDE.md`. 24,000 bytes per file |
| Skills | Text yes; lines that name Claude tools no | `SKILL.md`, a shared format | `.agents/skills` | Reads `~/.claude/skills` | `.agents/skills`, or its importer |
| Agents | Body text only | Front matter: model, tools | TOML files; importer | Own Markdown front matter | Own Markdown; the importer drops the model |
| Guards that refuse a call | The judging code is Python | Hook input and output; Claude tool names | Nearly the same format. Two gaps below | Needs a small JS plugin that throws or denies | Another shape: `toolCall`, `{"decision":"deny"}`. User and workspace hooks let the call run when they crash |
| Stop and turn checks | No | The session record's line format | `Stop` exists. Its record has another format, which Codex calls unstable | No hook of that name listed. Record is SQLite | `Stop` exists. Line format unknown |
| Judge checks (a model gives a verdict) | No | `claude -p`, one home | `codex exec --json` | Unknown | `agy -p --output-format json` |
| Git mailbox | Storage yes | Session id from `CLAUDE_CODE_SESSION_ID`; the wake | Id is in the hook input. Wake: unknown | Id is in plugin calls. Wake: unknown | Id is in the hook input. Wake: `/schedule`, untested |
| Waiting page | Store yes, page not yet | claude.ai artifact, until the cutover | Same page once moved | Same | Same |
| Merge tool, janitor sweeps, lints, CI, git hooks | Mostly yes | A few env names, session-end payloads, `.claude/` paths | Runs from its shell | Same | Same |
| Session and lane start, session sends | No | Claude cloud and desktop tools | Subagents; Codex Cloud. Match: unknown | Subagents. Hosted cloud: unknown | Subagents; Remote Agents |
| Output style, mods | Style text yes, mods no | Claude Code formats; the mod host | Style as rules text. Mods: none known | Its own plugins | Importer converts plugin manifests. Mod code: unknown |

**Two Codex gaps to record:**
- **"Ask" does not stop the call.** Codex marks the hook failed and runs the call. Our one live "ask" is the owner's own model-cap write (`cap_verdict`, `hooks/guard_model_cap.py:258`).
- **File edits arrive as `apply_patch` with a patch in `tool_input.command`.** Our Write and Edit rules read a path, so they would not see the file.

## Worth doing now

**1. The record, and nothing else.**
- **Gain with Claude alone:** a session that is asked to "make it portable" finds the answer and does not start a rewrite. The ruling gets a home on main.
- **Proof:** the record lints pass on the pull request, and `git grep portable-own-features origin/main -- docs/decisions` finds the section.

**Looked at and left out:**
- **A shared reader for hook input.** 26 hooks parse stdin (survey count). Rewriting them changes working guards and gains nothing today.
- **Moving every record reader into `_transcript.py`.** Most answer different questions.
- **Deleting the copy at `decision_watch.py:182`.** Its docstring says no hook row or mod runs that check, so the gain is about nil. Take it when that file is next edited.
- **`.agents/skills` links or a `.codex` folder.** This is what item 214 deleted.
- **A new check for Claude-only code.** No mistake is on record.

## What waits, and for which event

| Event | Then |
|---|---|
| Page cutover (slice 3, its own grant) | The page and its answers stop needing claude.ai. This is the largest untying, and it is already planned for its own reasons. |
| He names a platform and has it installed | 1. Re-read its hook, skill and import pages. 2. Run the vendor's importer in a scratch home and list what is missing. 3. Make one refusal work end to end, such as a force push. 4. Only then write that platform's part beside each act: input, output, edit tool names. |
| That refusal works there | Record reader, model caller, session id and wake, in that order. Each has or gets one home. |
| He wants cloud work there | Lane start and sends. Whether local hooks run in Codex Cloud or Antigravity Remote Agents is unknown. |

If he picks for least work, Codex looks closest for guards and OpenCode for rules and skills. That is a reading of docs, not a test.

## Where it is recorded

1. **`docs/decisions/tool-names-one-table.md`:** add `## Off Claude` after "The families", about 25 lines. It holds his Nov 13 and Dec 10 words, "an agent platform is one more kind of platform", the table above, the two Codex gaps, the wait events, and each page with its read date. Add the left-out items to "Rejected". It already holds his three-stage order, so a new record would split one question.
2. **`docs/decisions/page-moves-off-claude-artifacts.md`, Scope:** keep his quote and add a pointer to the new section.
3. **Regenerate `docs/concepts/hook-plumbing.md`** if the catalog check asks. It cites this record.
4. **Triage, on the record branch:** close step `off-claude-considerations`, and point ruling `portable-own-features` at the section. It still names the dropped step `upstream-session-raises`.

**Risk:** the product facts go stale. The dates and "re-read first" cover that. Do not restate counts such as 60 handlers in the record.

## Owner decisions

None now. The one that starts work is which platform, and he need not pick until he wants to try one.

## Deviations

- I made one web read that the brief did not name: the Codex import page. It carried no private data.
- I did not re-check every survey line, only those cited above. The other platform cells come from the survey's page reads.