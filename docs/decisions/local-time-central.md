# Sessions speak times in US Central

## The ruling

Owner, 2026-10-12: a session tells the owner times in US Central (America/Chicago), DST-aware, 24-hour clock. It says "21:40 CDT", never a
UTC time and never a 12-hour time.
Every clock time the session gives the owner names its zone, each time, not once per message (owner, 2026-11-02 13:10 CST).

`hooks/local_time.py` gives each session the current Central time as one line, for example `Local time: 2026-10-13 21:40 CDT (UTC-05:00)`.
In winter the line reads CST and UTC-06:00.

- `UserPromptSubmit` runs it on every prompt. When the session's folder is gone, that run also prints one more line (decision `an-agent-outside-its-home-tree-must-stop`, Prompt notice). On a turn where a judge call in the hook failed, that run prints one JSON object instead: the shared judge alert in `systemMessage`, and in `additionalContext` the judge line, then the held text, or over the cap a file path and a preview (decision `judge-fail-alert`). `SubagentStart` runs it with `--agent`, which prints `hookSpecificOutput.additionalContext`
  JSON and never reads stdin.
- The hook codes the US rule: DST runs from the second Sunday of March to the first Sunday of November, at 02:00 local. It reads neither
  zoneinfo (Python on Windows often has no tz database) nor the machine zone.
- The hook is advisory. On an internal error it writes one `local_time:` line to stderr and exits 0; the output held so far still prints. It prints
  its output when the run ends, and saves the owner's message to the feedback log before any judge call.
- A session reads any later time from `~/.claude/bin/now-central` (bare `HH:MM CST`, `--full`, `--iso`), never from memory (owner, 2026-11-08 10:17 CST). In a send, or through `now-central --fill`, a session writes a fill mark instead (see The fill mark). The printed time line ends with that pointer, which names the mark. The stamp it saves does not.

Reason: sessions saw only UTC and answered in UTC, which shows the wrong date for the owner every evening.

Kind: process
Home: hooks/local_time.py
Home: bin/now-central
Home: hooks/send_fill.py

## The fill mark

`bin/now-central --fill` reads stdin, replaces each mark with a Central time, and writes the text to stdout. One call reads the clock once, so every mark in that call gets the same time. Bytes go in and out unchanged: Windows adds no carriage return, and a byte that is not UTF-8 comes back as it went in.

Question 40's ruling and its not-built list are in the mark-only decision, `clock-fill-mark-only`.

Marks (`FILL_TOKENS` in `hooks/local_time.py`):

- `@@NOW@@` becomes `HH:MM CST` or `HH:MM CDT` (`central_hhmm`).
- `@@NOW:full@@` becomes `YYYY-MM-DD HH:MM CST` or `CDT` (`central_full`).
- `@@NOW:iso@@` becomes `YYYY-MM-DDTHH:MM:SS-06:00`, or `-05:00` in DST (`central_iso`).

Exits (`main` and `fill_stdin` in `bin/now-central`):

- 0: each mark is filled, and the text is on stdout.
- 3: stdin holds no mark. One line goes to stderr. Nothing goes to stdout, and nothing is written.
- 2: any other argument, or more than one argument. Usage goes to stderr.

Where it lives:

- `fill(text, at)` in `hooks/local_time.py` does the replacement. The marks map to `central_hhmm`, `central_full` and `central_iso` in that file.
- `fill_stdin()` in `bin/now-central` holds the exit 0 and exit 3 paths. `main()` routes `--fill` to it.
- `NOW_CENTRAL_POINTER` in `hooks/local_time.py` is the pointer the time line prints. It names `@@NOW@@`, the send tools and `now-central --fill`.
- `hooks/send_fill.py`, a PreToolUse hook, fills each mark in each string of a send tool's input (`SEND_TOOLS` in `lint/_transcript.py`). It returns `updatedInput` with no permission decision. It fails open with one stderr line.
- `bin/mail send` fills each mark in the body.
- Tests: `lint/test_now_central.py`, `hooks/test_send_fill.py`, the `SendFill` cases in `hooks/test_mail.py`, and `SendFillRow` in `lint/test_settings_matcher.py`.

Why the send path fills (page item 1189; step:message-time-from-clock): sessions type header times by hand, and the times run ahead of the clock. Owner, 12:03 CST Dec 17, 2026: "can keep for now (since it is an improvement no?) and fix the cause too?".

Cost: at most one Python start and at most one clock read per send tool call, no file, no child process. `bin/mail send` adds at most one clock read in its own process.

Known miss:

- A typed time that rule `message-time-matches-clock` does not read still passes.
- A message that talks about a mark gets it filled.
- `send_later` and `create_session` prompts are not filled.

## A message's own time matches the clock

- **Message time matches clock** (rule `message-time-matches-clock`, guard rule that denies a send whose header time is off the clock, or typed near it). Risk kind: incident. Incident: on 2026-11-07 the claude-settings coordinator stamped its send_message headers 10 to 25 minutes ahead of the clock, twice ("13:40 CST" sent at 13:22 CST, "13:50 CST" at 13:26 CST). A lane caught it. Harm: wrong times mislead triage's records, owner-ruling times and age-based checks.
  - Form: the header is the first non-blank line of a message sent with a tool in `SEND_TOOLS` (`lint/_transcript.py`), after optional markdown lead characters. It starts with a label of one to four words, then `,`, `:`, a spaced dash (`-`, `—` or `–`) or only a space, then the time. A `[` or `(` may come just before the time. A line whose first word is a date (`2026-11-14 01:40 CST: go`) is no header, so it is not read. The time has an optional `YYYY-MM-DD`, a 1- or 2-digit hour, optional `:SS`, and CST or CDT in any letter case. Examples: `Coordinator, 13:28 CST: ...`, `Triage, 7:40 cst: ...`, `Now: 13:28 CST`, `coordinator 13:28 CST`, `[coordinator 13:28 CST] ...` and `Coordinator (13:28 CST): ...`. A list marker (`-`, a bullet, a dash or `N.`) before the label is read past. Consultant, 2026-11-15 03:01 CST: a header with no separator is read, and a stamp with no separator is refused too. The pick rests on the owner's 2026-11-14 20:18 CST words. It covers PR 3484 only, the guard change for step `message-time-from-clock` (ruling record `own-3484-a`). The owner did not type it, and it reopens if the owner says otherwise. The form was inferred from the step's wording, because the original messages were not seen. A stamp with words after its zone is also refused. The guard judges that one stamp by its position. It guesses nothing from prose. PR #4974 (the port of the header-stamp forms onto main's hooks) has the same no-separator form. It has no ruling of its own yet, and it waits for the owner or the consultant.
  - Verdict: deny when the zone name is wrong for the season, whatever the minutes (local_time's DST rule names the current zone, so `07:08 CDT` at 07:08 CST is refused). An undated stamp is refused from 1 minute behind the clock to 60 ahead. It is read as a signed minute-of-day offset in [-720, 720), across midnight. One more than 60 minutes ahead is read as a quote from an earlier day, and passes. A dated stamp is refused from 1 minute behind, with no upper limit. A stamp more than 1 minute behind passes when its zone name is right. A label whose first word is `Owner` or `Owner's` relays a quote: it is refused only more than 1 minute ahead. The two forward targets, the ccd and claude-code-remote `send_message`, judge every label that way: the desktop app forwards a filled `SendMessage` to them, so a filled time looks typed. `SendMessage` and `mail send` hold the sender's own text, so there a typed time near the clock is refused. The 1-minute window and the `Owner` label are the building lane's pick (2026-12-20), not an owner ruling. They replace the 2026-11-07 14:48 CST pick that a stamp behind passes. Measured once on 2026-12-20 by a scratch script not in the repo, over 14 days of local transcripts on one Mac: of 3350 headed sends, 948 were 2 to 60 minutes ahead. The refusal prints the real time. The 60-minute edge and the wrong-zone refusal: lane pick 2026-11-08 07:14 CST. The 1-minute edge behind and the `Owner` label: page item 1189 and step:message-time-from-clock.
  - Mail send: a Bash or PowerShell command that runs `mail send` is judged on the first non-blank line of its body, the same way (`mail_header_hit` in `hooks/guard_merge.py`). The body is the text that `send_texts` in `hooks/send_text.py` reads: a heredoc, a here-string, a file on stdin, the output of a piped echo, printf, PowerShell string, Write-Output or Get-Content, or the file of `--body-file`. A body the reader gives no text for passes. A command that only quotes the words sends nothing and passes.
  - Written times (step `stamp-check-page-and-roadmap`). Incident: on 2026-11-07 triage 6 wrote page item 364 with `added` `2026-11-07T20:16:00Z` at 20:14Z, and roadmap step `updatedAt` values ahead of the clock. It refuses a written ISO-8601 instant with an offset when it is more than 1 minute ahead of the clock, with no window. A value behind passes. Both sides are cut to the whole minute. The refusal prints the time in Central and in ISO form. It judges these values:
    - `added` in an ArtifactData write to collection `items`: set, update, each batch write, the document inline or through `file_path`, and a `str_replace` of `added`.
    - A `str_replace` whose new text is a time fragment, such as `T20:24:00Z`, is judged on the day that puts it nearest the clock. A behind fragment passes, and so does yesterday's late time after UTC midnight.
    - In `roadmap/data/steps/<name>.json`: `updatedAt` in a Write, and each instant in an Edit's or MultiEdit's new text, with or without a key. A step holds only past times.
    - In a Bash command: an `updatedAt` key with a single- or double-quoted value after `:`, `=` or jq's `|=`. The key may be bare, quoted either way, or closed by `]`. A `==`, `!=` or `>` compare passes. It judges only the last such literal, so a repair that rewrites an ahead value to the right time passes.
  - Passes: every other stamp, such as a quoted owner-ruling time later on the header line, a stamp on a later line, or a message with no header. Also a time in an items document's prose (`note`, `why`) or other field, another collection, a value with no offset, and `updatedAt=$T`, where the shell variable holds the value. An override lifts it.
  - Steer: the refusal names three fixes. Write `@@NOW@@` where your own time goes. Or, if the first line quotes someone else's time in header form, open the message with your own label first. Or, if the first line names a future time such as a deadline or an ETA, move it off the first line. The clock is cut to the minute before the compare, so a dated stamp and an undated one judge the same.
  - Known miss: a label of 5 or more words, a stamp more than 1 minute behind the clock, an undated stamp more than 60 minutes ahead, and an `Owner` label at or behind the clock. A typed time from 1 minute behind the clock to 1 minute ahead, on a forward target. Also a comma inside a multi-word label (`Owner of the lane, north, 13:40 CST`). Also a line that opens with a date, then a time (`2026-11-15 03:30 CST: go`). Also a sender's time in any other form, such as `13:40 CST, coordinator here`, and commit messages (no incident). Also other page time fields such as `replied` and `ruled` (no incident). In a shell command: an unquoted `updatedAt` value, a jq `--arg` value, and a literal set in a shell variable first. Also a command whose ahead value is not its last `updatedAt` literal. In any written value: a space as the date separator, an hour-only offset such as `-06`, and a time fragment with no `T`. A bare time fragment in a step Edit, and a step file written through a GitHub tool (no incident). A str_replace fragment more than 12 hours ahead reads as behind. A bold label closed before the time, such as `**Coordinator:** 01:40 CST`, and a label that spans date words after a comma, such as `Coordinator, Nov 15 01:40 CST`. A date, then a label, then a time, such as `2026-11-15 Coordinator 01:40 CST`. A mail send body the reader gives no text for passes, such as one behind a `|&` pipe, a `mail send` inside `$(...)` or backticks, or a body file that an earlier part of the same command writes, which the reader reads at its old text.
  - Known false alarm, each costing one retry. For the first four, the refusal names the fix.
    - A quoted stamp in header form from 1 minute behind to 60 ahead, such as `Triage, 13:21 CST: ...` at 13:22 CST. An `Owner` quote, or any quote on a forward target, only from 2 ahead. Open with your own label instead.
    - A first line that names a time in that window, such as `ETA: 07:45 CST` or `PR 12 merged - 07:40 CST deadline`. Move the time off the first line.
    - A first line such as `Label 13:40 CST deadline` with the time in that window. A label with no separator is a header. Move the time off the first line.
    - A dated quote from the other DST season, such as `Owner, 2026-10-30 16:20 CDT: grant` sent in winter. The wrong-zone check refuses it whatever the minutes. Open with your own label instead.
    - A `mail send --body-file` whose header time `now-central --fill` wrote at most 1 minute earlier. Write `@@NOW@@` in the file, and `mail send` fills it.
    - A Bash fixture with a deliberate future `updatedAt`, such as a `curl -d` body or a heredoc. Write it through the Write tool, or put the value in a shell variable.
    - A read-only grep for an `updatedAt` literal that is ahead of the clock. Put the value in a shell variable.
    - A Bash test or echo that quotes an ahead value, such as `assert row == {'updatedAt': '<ahead>'}`. Put the value in a shell variable.
    - A step Edit whose prose or other field holds an instant ahead of the clock. Write the whole file with Write, which reads only `updatedAt`.
    - A fragment fix to an older item, to a time up to 12 hours later in the day than the clock. Example: yesterday's `T18:00Z` set to `T19:00Z` at 08:00Z. Write the whole value.
  - Cost: at most one clock read per send tool call, and per ArtifactData, Write, Edit, MultiEdit or Bash call that carries a judged value, inside the guard process the PreToolUse matcher already starts (unmeasured). A call that carries a `message` string also imports `lint/_transcript.py`, at most once (unmeasured). At most one local file read, only for an ArtifactData items write that carries `file_path` and no inline data (unmeasured). No transcript read, process or timer.
  - Tests: family `message-time-matches-clock` in `hooks/test_guard.py`.
