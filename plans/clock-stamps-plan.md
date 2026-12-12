# Time stamps from the clock: brief and plan (Plan opus, 09:38 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: a time that a session writes (in a ledger sheet entry, a report, a record, a message to a lane) always comes from the clock, with no step the session can forget. The owner's words (09:33 CST Dec 2, 2026): "can you send an explore agent to surf the webt o see if there's just better and automatic ways to clock the time ie a script or something on github or a mod or soemthing u can just run like a variable and it autosets itself to the time? send a plan agent as well maybe it can think of something creative". A separate Explore agent is searching the web; you design from the repo side and may be creative.

The mistake (three times in two days, one session): it appended an entry to its ledger sheet (a Markdown file outside the repo, written by a Python heredoc in Bash) with a time typed from memory, 4 to 5 minutes off the clock. The rule exists as prose: root CLAUDE.md and the output style say "Read a time from `~/.claude/bin/now-central`, never from memory" (rule style-time-central-24h). Existing pieces to read: `bin/now-central`; hooks/local_time.py (a UserPromptSubmit hook that prints "Local time: ..." at each prompt; its tests hooks/test_local_time.py); any check that reads times in reports (grep lint/report_guard.py for "CST", "now-central", "time"); how mods/ add things to the interface (mods/ folder, skill plugin-authoring if present); what a PreToolUse hook here may change in a call (hooks/guard.py: does any guard rewrite input, or only allow, ask or refuse?).

Task: propose routes that make a wrong time impossible or self-correcting, and pick one. Weigh at least: (a) a placeholder token the session writes (for example `@@NOW@@`) that a hook or the write helper replaces with the clock's time, so the session never types a time; (b) one small append helper (`ledger-log "<text>"`) that stamps the entry itself and is the only way the sheet is appended; (c) a check, at write or at Stop, that refuses a typed time that differs from the clock by more than a few minutes in an entry stamped "now" (how would it know an entry means now, not a past event?); (d) the session's shell exporting the time in a variable; (e) something better you find. For each: its home (file:symbol; extend an existing home before building a second), its cost stated as process starts and files read per call (rule outcomes-mechanize-rules: never on every tool call; no new long-lived process), how it fails (false alarms on honest past times quoted from records; a guard that false-alarms is spent), and the red test that proves it.
Rulings to weigh as arguments: outcomes-mechanize-rules; building-guard-needs-incident (met); building-one-home-per-capability; guard-guards-mistakes-only; style-time-central-24h (US Central, 24-hour, the zone on every time).

Report, at most 30 lines: the pick and why the others lose, each change with home, cost and red test, risks, and open questions for the owner as options with a recommendation.

## Plan, word for word

**Pick: (b) with (a) folded into it, then a narrow (c) as backstop.** The session writes the token `@@NOW@@` and pipes the entry through the clock helper, which fills in the time. A position-only guard on the sheet then catches the day the helper is forgotten. Nothing was run or edited; this is from reading `origin/main`.

**What the repo already has**
- `hooks/guard.py` only allows, asks or denies (`guard_core.refuse`); it never rewrites a call.
- The one rewriter is `hooks/stall_watch.py --hook` (`updatedInput`), and its settings row exits on MINGW, so no rewrite exists on Windows today.
- A clock-match guard already exists: rule `message-time-matches-clock`, in `hooks/guard_merge.py` (`written_time_hit` and the header-stamp check above it). It judges a stamp by its position, never by prose, and passes stamps behind the clock.
- No ledger writer exists in the repo, and the sheet's path and entry shape are not in the files I read (see Q1).

**Why the others lose**
- **(a) as a hook rewrite:** it would be a second `updatedInput` writer on Bash beside `stall_watch`, and it would rewrite any command that merely mentions the token (a grep, a test). A filled Write also leaves the harness holding text that differs from the file.
- **(d) shell variable:** `$NOW` is silently written as a literal inside a quoted heredoc (`<<'EOF'`), which is the incident's own write path. A zero-fork bash form (`TZ='CST6CDT,M3.2.0,M11.1.0' printf '%(%H:%M %Z)T'`) exists, but it is a second home of the DST rule and can still be forgotten.
- **(c) alone:** it only refuses and never supplies the time, so every slip costs a retry.
- **Mods:** `mods/*/hooks/register.mjs` draw panels and a status line for the owner; the session does not read them, and a mod tool-call hook is (a) again.

**Change 1: the fill filter**
- **Home:** new `local_time.fill(text, at)` in `hooks/local_time.py`, and a new `--fill` form in `bin/now-central`. It reads stdin, replaces `@@NOW@@`, `@@NOW:full@@` and `@@NOW:iso@@` through the existing `central_hhmm`, `central_full` and `central_iso`, and writes bytes to stdout. Input with no token exits 3.
- **Use:** `now-central --fill <<'EOF' >> sheet.md`; it works the same for a report, a record or a `bin/mail` body.
- **Cost:** one process start per entry, in place of the Python heredoc's own; one module read; nothing per tool call.
- **Red test:** in `lint/test_now_central.py`, with the clock pinned, stdin `- @@NOW:full@@ merged\n` gives `- 2026-12-02 09:33 CST merged\n` with no `\r`. Today it exits 2 with usage. A second case: no token exits 3.
- **Prose:** the rule line in `output-styles/shiv-stylisms.md` and `NOW_CENTRAL_POINTER` gain "or write `@@NOW@@` through `now-central --fill`".

**Change 2: the sheet guard**
- **Home:** extend `guard_merge.written_time_hit` under the same rule; no new hook row.
- **What it judges:** only a Bash append, Write or Edit whose target is the sheet, and only the entry's leading stamp, and only if that stamp is new in the call. It refuses a literal that is 2 to 60 minutes off the clock in either direction. The token, `$(now-central)`, body stamps and stamps over 60 minutes old pass.
- **Cost:** no process start and no file read; a non-sheet call stops at one path regex.
- **Known false alarm:** an entry headed with an honest event time from the last hour. The refusal names the fix: head with now, put the event time in the body.
- **Red test:** in `hooks/test_guard.py`, a sheet append headed `09:28 CST` at a pinned 09:33 CST is denied; today it passes. Pass cases: body stamp, token, 90-minute-old head, another path.

**Risks**
- The pointer text is pinned in four places (note `time-literal-in-four-places`) and by `test_now_central`, `test_local_time`, `test_feedback_inbox` and `test_shared_names`; the test author has to move those first.
- A PowerShell pipe to a native program can re-encode text, so the helper is only safe from the Bash tool unless Q3 is taken.
- Change 1 alone can still be forgotten; only change 2 makes the slip self-correcting.

**Questions for the owner**
- **Q1. What are the sheet's path pattern and entry-heading shape?** Change 2 cannot be written without them. The only sheet path in the repo is `ledger/<repo>-open-work.md` (decision `search-claim-matches-search`); I could not confirm it is the file from the incident.
- **Q2. Window or no literal at all?** Option A is the 2 to 60 minute window above (recommended: it keeps honest old stamps). Option B refuses any literal head stamp on the sheet, which is stricter but alarms on every backfilled entry.
- **Q3. Add `--append FILE` so the helper writes the file itself?** Recommended yes: it avoids the PowerShell encoding risk and gives the guard one command shape to pass.
- **Q4. One lane or two?** Recommended two: change 1 now, change 2 once Q1 is answered.

## Refuter verdict (opus, 09:43 CST Dec 2, 2026): HOLDS WITH CHANGES

- Change 1 (the `@@NOW@@` fill in `now-central --fill`) holds. Its gap: it only appends; a stamp edited into an existing line (`fed:`, `ANSWERED`) needs the fill piped into the edit script, or is out of scope.
- Change 2 (the sheet guard) fails as written: a done-sheet merge line LEADS with the merge time, an honest event time 3 to 10 minutes old (lines 665 to 675), so it would refuse nearly every merge log; the stamp that means "now" (`REST 09:06`) sits in the body and passes. The existing rule message-time-matches-clock refuses only stamps AHEAD of the clock (guard_merge.py:4094); "either direction" departs from decision local-time-central.
- Simpler route: land change 1 alone with the prose pointer; drop change 2 until a "now" position can be told from an event position; if a backstop is wanted, put it on the read-stamp position (`REST HH:MM`, `fed: HH:MM`), ahead-only.
- Q1 needs no owner: the sheets are `ledger/claude-settings-open-work.md`, `-done-work.md`, `-gripes-owner-decisions.md`.
- Web search (Explore, 09:40): nothing ready-made stamps a session's writes; only a PreToolUse `updatedInput` rewrite could, and on this Windows PC no rewriter runs (settings.json:297).
