**Verdict: revise.**

Building nothing for another platform is right. Three premises fail in part, the planned table is mostly text that nobody can act on, and the plan leaves out two rulings on main. Read at origin/main 523ffa00e3 and origin/roadmap f0a2b16acb. I checked vendor facts against the pages already saved in the scratchpad and ran nothing on another platform.

Extra parts in the input: none that argue for the plan.

## Premises that fail

1. **"Porting early fails, because he deleted the Codex setup" (page item 214).** The conclusion stands, but this evidence is weak.
   - The item is about banchi only, on Nov 4. It predates his Nov 13 words ("translatable across systems") and Dec 10 words ("I plan on becoming code platform agnostic").
   - Part of it was overturned. Step `banchi-agents-md-symlink` holds his Nov 15 words, "Add a pointer for banchi", and says the `AGENTS.md` part of banchi's decision D135 "no longer holds".
   - The same item also offered "Port to claude-settings", and he did not pick it. That is the better evidence.
   - Fix: rest the case on the brief's own limit (no second platform, so no test). Cite item 214 only for "copies drift", with its date, its banchi scope and the Nov 15 change. "Already deleted" is unchecked: I found the pick, not the deletion.

2. **"No converter is needed for rules on two of three."** This fails for his global rules.
   - `~/.claude/CLAUDE.md` is one line, `@<repo>/CLAUDE.md` (install.sh:1173-1174). An importer that copies that file copies a pointer.
   - Antigravity's rules page says `@filename` "Does not inline file contents".
   - On Codex and OpenCode, `@path` handling is unknown. The pages I read name none.
   - Codex's import page also tells the user to review hooks "whose behavior may differ after import", and tool restrictions. So "imports hooks" does not mean they work.
   - The plan's table hints at the `@path` limit, but its premise row says the opposite.

3. **"Two Codex gaps to record."** There are at least four.
   - **Rewrites fail.** Codex accepts `updatedInput` only with `permissionDecision: "allow"` and reports other shapes as errors. Our hooks send it with no decision, by design: hooks/guard_core.py:2471 and :2543-2544, hooks/send_fill.py:40, hooks/stall_watch.py:894, :902 and :942, hooks/guard_handoff.py:1260.
   - **New hooks are skipped until trusted.** A hook that is new, or whose definition changed, does not run until he trusts it. A guard can be off with no refusal.

4. **"Whether local hooks run in Codex Cloud is unknown."** Partly answered on the saved page. Its "Hooks with cloud orchestration" section says cloud orchestration supports only Global MCP hooks, not command hooks or hooks from local configuration. Whether that covers every Codex Cloud task is unknown.

## Premises that hold

- Nothing can be tested off Claude today (brief).
- Ruling `portable-own-features` has no home on main: a grep finds it only on the record branch.
- The guard reads `tool_name` (hooks/guard.py:2300) and `tool_input.command` (:2224), and prints the deny shape (hooks/guard_core.py:2562). Codex's page documents the same shape.
- "Ask" does not stop a call on Codex. Our one live ask is the model-cap write (hooks/guard_model_cap.py:258-260).
- Codex file edits arrive as `apply_patch` with the text in `tool_input.command`.
- One model caller for judge checks (hooks/decision_watch.py:963, docs/map/homes.md:15). The mod `plain-diff` also calls a model (mods/plain-diff/hooks/register.mjs:250), but it is not a judge.
- `read_transcript` at hooks/decision_watch.py:182 is a real copy, and its docstring says no hook row or mod runs that file. The other direct readers I opened ask different questions.
- 12 hook events, 60 handlers, all of type command.
- Antigravity ignores a workspace `CLAUDE.md`, and its user and workspace hooks let the call run when they crash.

Unknown: the survey's "26 hooks parse stdin", and the OpenCode and Antigravity cells not named here.

## Gaps

- **Messaging is missing, and his Nov 13 words name it first.** Decision `mailbox-core-waits` (owner, Dec 16) already holds the git-mailbox part until all else lands. The "What waits" table does not mention it.
- **The wake is not a blank "unknown".** `page-moves-off-claude-artifacts`, line 9, already sets the design: a plain mail file that any tool's waker can read, and each waker needs its own cost record. Point to it.
- **A parked item is missing.** The automatic lane list waits for "moving pages and messaging off claude platform" (docs/decisions/session-tiers.md:104, owner, Dec 21).
- **The transcript reader has its own record**, `hooks-share-the-transcript-reader`. The section should point there and not restate it.
- **The second proof is weak.** `git grep portable-own-features` shows only that a word is present. Better: each of the brief's five questions has an answer in the section, and each vendor claim has its page and read date.

## What does not pay for itself with Claude alone

The plan has one "do now" item, the record, and half of it does not pay:

- **Does not pay: the three platform columns.** They go stale, many cells say "unknown", and the plan's own first step on the day he picks is to re-read those pages. The claimed gain, stopping a session from starting a rewrite, has no incident behind it.
- **Pays: his words, "build nothing until he names a platform", and what ties each part to Claude.** This gives an open ruling its home on main, which the rules require. The ties can be checked in our own code.

All five left-out items are rightly left out.

## Simpler route

Same files and no new record, but about 12 to 15 lines and no 11-row table:

1. His Nov 13 and Dec 10 words, and one rule: an agent platform is one more kind of platform, and nothing is built for it until he names one and has it installed.
2. One short list of ties, each pointing to its home: hook input and output, the session record, the judge call, the session id, the page, the mailbox, and session starts and sends.
3. One line per platform with the page and date: what it reads as is, and the one thing that breaks first.
   - Codex: rewrites, "ask", `apply_patch`, hook trust.
   - OpenCode: needs a JS plugin to refuse a call.
   - Antigravity: another output shape, and hooks that fail open.
4. The wait events, with messaging added.

It gives up the full comparison grid. Put that in the reply to him if he wants it. The brief asks what each platform offers "for the same job", and the one-line form still answers that.

## Slices, in order

1. One docs-only pull request: the short "Off Claude" section in `docs/decisions/tool-names-one-table.md`, the added "Rejected" lines, and the pointer in the Scope line of `page-moves-off-claude-artifacts.md`. Regenerate `docs/concepts/hook-plumbing.md` only if the check asks.
2. After it merges, on the record branch: point ruling `portable-own-features` at the section, replace its dropped step `upstream-session-raises`, and close step `off-claude-considerations`.
3. Nothing else until he names a platform. Then one refusal, end to end, on that platform.

## Deviations

I made one empty temporary file in the scratchpad root, outside my own folder, and deleted it at once. No repo file changed.
