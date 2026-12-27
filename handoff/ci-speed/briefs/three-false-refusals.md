# Lane `lane/three-false-refusals`: three guard rules refuse commands that do no harm

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main. Each case below was met in normal work on Dec 26, 2026. The commands are as sent; `...` is as the sender cut it.

**1. `other-checkout`** (hooks/guard.py, the refusal near the reason "write into another checkout"). A `cp` whose SOURCE stands in another checkout, and whose target starts with a variable set in the same command:
`V=/Users/shivinate/Developer/banchi-design-review/review/sessions/saved; mkdir -p $V/handoffs; cp /Users/shivinate/Developer/banchi/.claude/worktrees/pricing-blind-ef747e/docs/notes/pricing-inventory.md $V/pricing-inventory.md`
It named the source as the written path. The target lies outside every checkout. The harm to keep: a write into a checkout that is not the session's own.

**2. `handoff-shell-write`** (hooks/guard_handoff.py). Copies OUT of the handoffs folder, of other sessions' files:
`V=/Users/shivinate/Developer/banchi-design-review/review/sessions/saved; mkdir -p $V/handoffs; H=/Users/shivinate/.claude/handoffs; for i in <six session ids>; do cp "$H/$i.md" "$V/handoffs/$i.md"; cp "$H/$i.inbox.md" "$V/handoffs/$i.inbox.md"; done; ls $V $V/handoffs | head -30`
Nothing is written into the real folder. The harm to keep: a handoff written by a shell command.

**3. `env-file`** (hooks/guard_env.py; decision env-file-stays-unread; note env-guard-prose-reader-false-alarms in docs/debts/notes.md; roadmap step env-heredoc-false-alarm). Three cases of one shape, `cat > <file>.py <<'EOF' ... EOF` and then `python3 <file>.py`:
- the body holds a Markdown sentence inside a Python string, with the file's name in backticks;
- the body holds `KEEP = re.compile(r'(main|stable|pages|roadmap|lease/.*|mock-.*|tmp-.*|gh-readonly-queue/.*)')`, and the refusal named the contents of '.*';
- this session's own: /tmp/claude-0/s/536499221305/scratchpad/briefs/env-file-case.txt (command, then refusal).
The body reader reads a heredoc as Python only when the heredoc feeds the interpreter itself. Here the body goes to a file, so it is read as shell: backticks become commands, bars become pipes, `.*` becomes a glob. The likely fix: a quoted heredoc written to a file is read by the language of that file (its extension: .py, .js, .mjs, .md, .txt, .json), by the readers that exist.
**The protection stays whole.** A body that opens, prints, copies or commits an environment file is still refused, in Python, in Node and in a shell script written that way, and also when the file is run in a later call as today's rule sees it. An unquoted heredoc expands in the shell, so it stays read as shell. Never read, open or create a real environment file for a test: the cases use the suite's own fixtures.

**What the plan must settle:** where each rule takes its target from (one shared reader of `cp` operands and of variables set in the same command, if the code has one: reuse it, write no second); how a loop variable and a `$V` with a known value resolve; what an unknown value does (keep today's answer).

**Files.** hooks/guard_env.py, hooks/guard_handoff.py and the lines of hooks/guard.py that feed `other-checkout`; their cases and planted faults. Hands off guard_core.py, guard_frozen.py, guard_readonly.py (another session) and hooks/guard_merge.py (lane desktop-close-branch).

**Records.** The three decisions, in place, where a sentence is false after the fix; the note, whose list gets shorter; no new record.

**Done when:** each case above is red first (refused today) and passes after; controls stay refused, one per harm named above, with the same spelling tricks (variable target, loop, heredoc to a file); the rest of the three rules' families pass.
