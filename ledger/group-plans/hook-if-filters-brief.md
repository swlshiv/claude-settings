# Brief for a Plan agent: hook `if` filters, built so that nothing is missed (Dec 3)

Repo: swlshiv/claude-settings (local checkout C:\Users\ShivamSemwal\Clones\claude-settings, read main; write nothing; start no heavy command; grep narrow paths and exclude .claude/worktrees). GitHub reads with `gh` are fine.

## Background
A hook entry in settings.json can carry an `if` field so the harness starts the hook only for matching calls. Each hook start on this Windows PC costs about 3 process starts, and the antivirus scans each one (16.8 of 24 cores busy at 14:08 CST Dec 3). Decision hook-if-filters (owner, 2026-10-21) ruled a filter by file name for the config-file watcher (config_watch); it was never built: "The lane that applies this ruling is PR #551, a draft" (its line 12). Its reopen condition is "Windows process-churn fixes have landed" (its line 9), which is today's work. settings.json on main holds no `"if":` key.

## The owner's words (14:46 CST Dec 3)
- On "A ruling of yours that was never built: run the config-file watcher only on config files (3 fewer starts on most edits; a draft PR from long ago). Say 'build the config filter' and I feed it.": "look into it yeah"
- On "Widening that same filter idea to two more hooks carries a risk of a missed CI wake; I bring it as its own question after the first cut is measured.": "i mean take out the risk then just build well?"
So: look into the config filter first, and design the wider filters so the risk is removed, not accepted.

## What the plan must answer
1. The `if` field as Claude Code supports it today (read the docs; mark read or unknown): its syntax, which events and tools take it, how it matches a compound Bash command (`a && gh pr ready 12`, a command inside `bash -c`, a heredoc, PowerShell), and what happens on a syntax the harness does not know (does the hook run always, or never: never would be a silent hole).
2. PR 551: its state (REST), what it changed, why it stalled, and whether its diff still applies to main.
3. For each hook that could take a filter, read its code and say exactly which calls it needs to see: config_watch (settings.json about :473), ci_wake (:483; it wakes a session on `gh pr ready` and CI events; a missed call is a missed wake), prose_judge (:363), sim_boot_record (:383, :494), stall_watch (:333), reread_check (:393). For each: the filter that provably covers every call the hook acts on, and the cases a filter could miss (a compound command, an alias, a tool the hook also reads).
4. "Take out the risk": for each filter, the mechanism that makes a miss impossible or visible. Candidates: derive the filter text from the same constant the hook's own matcher uses (rule building-allow-list-is-the-constant), with a test that fails when the two differ; a test that runs each call shape the hook acts on through the filter; keep the hook's own in-code check so a too-wide filter costs only a start; never filter a hook whose trigger cannot be named by the `if` syntax. Say which hooks end up filterable with zero missed calls, and which should stay unfiltered (and be cut by another route, for example folding into one process, or the warm hook process planned separately in warm-hook-process-brief.md).
5. The count: process starts saved per Bash call, per Edit or Write, per Read, with file and line, and the measure to take before and after on this PC.
6. Rollout: settings.json changes reach only new sessions, and on this PC the owner copies settings.json to ~/.claude by hand: say how the change is proven live.
7. Tests first: the red cases a test author writes before any build (test-practices in docs/), including the scanner rule (comment openers and quotes inside strings) if any parsing of commands is involved.

Report: a plan of at most 60 lines, big rocks only, each claim with its file and line or the doc it was read from, or marked unknown.
