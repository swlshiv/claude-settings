# The four pace numbers and where each is read

## The ruling

The pace-numbers rule (`reports-batch-pace-numbers`, in the `shiv-stylisms` output style) gives four numbers after each merge, as OTHER items under Done. Numbers two and three come from the session transcript and, for the agents a Workflow call started, from those agents' own transcripts. `lint/pace_numbers.py` reads the transcript once the merge lands (`pace_numbers.py` `main`, which the merge tool calls). It prints two lines:

```
agents run: N, most at once: M[ (P still running)]
minutes with no agent running: K[ (note)][ (note)]
```

The notes are defined under "The covered span".

## Why

Owner, 00:50 CST Nov 25 2026, on the pace line "minutes with no lane running: unknown" (owner task fb-0050-2, the pace-gap task, then in the todo list, now archived on branch `archive/todo-md`), word for word: "how is stuff like this unknown? seems like a gap?"

Git, GitHub and guard.log hold no agent start or end, so numbers two and three had no source there. The session transcript holds each Agent or Task spawn and each task notice, with its time.

## Who reads the numbers

The merge tool reads all four once the merge lands. It prints one line per number, each starting `pace: ` (`merge/merge_pace.py` `pace_lines`, called from `after_lock` in `merge/merge.py`). `after_lock` is the shared end of both landing paths: the merge call, and the after-merge `--confirm` of a pull request the queue merged. The session copies the lines into its report and runs no command.

Owner, 13:16 CST Dec 22, 2026, on sessions that wrote "unknown, because I did not run the pace reader": "there needs to be some sorta hook/judge that's able to quickly allow math command to run and be inserted as the log". Approved at 13:19 CST: "yes approved fix this".

Owner, Dec 22, 2026, on a wall-clock line that ended when the queue built the merge commit: "Fix it".

- The window runs from the committer time of the first commit in `<base tip before the merge>..<head>` to the pull request's `merged_at`, when GitHub landed it. A merge of main into the lane adds no earlier start: main's commits sit under the base tip. The merge commit's git date is never the end: under a merge queue it is when the queue built the commit (PR 5415, the pull request that showed this: 18:20 CST printed, landed 19:12 CST). No call is added. The direct merge takes `merged_at` from the read after its merge call (`merge/merge_host.py` `merge`). `--confirm` on a queue-merged pull request takes it from its first read.
- Number one: the wall-clock span, both ends in US Central.
- Numbers two and three: `lint/pace_numbers.py` `main` over the session transcript. The session is `CLAUDE_CODE_SESSION_ID`, and the transcript is its chat file with the latest record (`hooks/swlshiv_precompaction.py` `find_transcript`). A session that moved into a worktree has a copy in each project folder, and the one written last can be stale.
- Number four: the `load-brake` refusals in guard.log inside the window, with their readings (`lint/guard_log_report.py` `window`). In a cloud session it reads `n/a (cloud)`, never 0. A 0 would claim a reading that was never taken.
- A number reads "unknown" only when the reader prints `unknown:` with its reason. With no base tip or no `merged_at`, one line says all four are unknown. A reader fault prints one `unknown:` line and never moves the merge's exit code.
- For a merge the tool did not land, the readers still run by hand: `python3 ~/.claude/lint/pace_numbers.py --transcript <session transcript> --between START END`, and `python3 ~/.claude/lint/guard_log_report.py --between START END --rule load-brake`.

Pick, not ruled: the window starts at the committer time, not the author time. A rebase keeps an old author time, so the committer time is when the lane's work landed on its branch.

## What counts as a span

- A Workflow call's agents have no launch record. Each one's span runs from the first to the last timestamp of its own transcript, `<session>/subagents/workflows/<run id>/agent-<id>.jsonl` (`hooks/own_session.py` `workflow_agent_transcripts`). The run's `journal.jsonl` holds no time.
- A span opens at an Agent or Task tool_use (`SPAWN_TOOLS`). Its launch result gives the agent id (`toolUseResult.agentId`). A spawn whose result is an error, or has no agent id, opens no span.
- A background agent's launch result has `isAsync` true. Its span closes at the earliest copy of its first task notice with status completed, failed or killed (`ENDING_STATUSES`). Failed and killed close it the same as completed.
- A foreground agent's span closes at its launch result's time. That result has the agent id and no `isAsync` true.
- A notice counts only in a queue-operation's content, a user record's text, or a queued_command attachment's prompt. Copies of one notice are one stop, at the earliest copy. A notice in a tool_result, a blob copy, or a compaction summary (a user record with `isCompactSummary`) does not count.
- A notice whose task id matches no agent start is ignored, as is one with no ending status. A background shell command is one case.
- A SendMessage to the agent after its span closed opens a new span at the send's time. A send while the span is open changes nothing. A send that failed (`is_error` true, or `toolUseResult.success` false) changes nothing.
- An end notice after a span closed, with no send since, moves the close to that stop. The span then runs to the later stop.

## The covered span

The covered span runs from the transcript's first to its last timestamped record. The window is clipped to it before any count: N, M, P and K use only the part inside it.

- Window time before the first record or after the last is not counted as idle. The idle line says so: `transcript covers from <ISO> on; <minutes> min before it not counted`, or `transcript covers until <ISO>; <minutes> min after it not counted`. `<ISO>` is the span edge in the UTC offset of the window's start. A note prints only for an overhang of one minute or more. `<minutes>` is the floor of the overhang.
- A window with no minute in common with the covered span, touching at one instant included, prints `unknown:`.

## What the lines mean

- N counts distinct agents with a span in the window. A resumed agent counts once.
- M is the most spans open at one moment. Ends sort before starts at one instant, so back-to-back spans do not overlap.
- P counts agents whose last span has no end notice anywhere in the file and that overlaps the window. It does not count spans open at the window's end: an end notice after the window end clips the span and does not make the agent still running. P appears on the first line only when above 0.
- K is the covered part of the window, less the time any span covers, floored to whole minutes. A window with records and no agent prints `agents run: 0, most at once: 0`, and K is the whole covered part.
- Each note sits in its own parenthesis on the idle line, so both can print.
- `unknown: <reason>` prints, and the exit code is 0, for an unreadable file, a file that is not valid UTF-8, an empty file, a window with no record in it, or a window with no minute in the covered span. A Workflow agent's transcript or folder that cannot be read prints it too.
- A window time with no UTC offset is an argument error (argparse exit 2). It prints no number and no `unknown:` line.

## Picks

These are the consultant session's picks. No owner ruling covers them.

- N counts agents, not spans, so a resumed agent is one.
- K is floored, not rounded.
- The lines use the glossary's term "agent". The transcript cannot count lanes: an agent is never a lane (GLOSSARY.md).

## Cost

Cost per landed merge: one local git read through `merge.git`, one read of the session transcript, one listing of its workflows folder and of each run in it, a read from each end of each Workflow agent's transcript (to the first timestamped line), one of guard.log, and, when the session has two or more copies, one read from the end of each, all inside the merge tool's own process (not pinned: no test counts the reads). No other process starts. No file is written. It adds no log, watcher or timer, and nothing runs at any other time. `merge/test_merge_pace.py` pins that `after_lock` prints the lines once per landed merge, and none when it is given no pace. Measured Nov 25 2026 for numbers two and three: 0.31 s wall, one run through `verdict`, on a session transcript of 16,061 records (`wc -l`) (not pinned: no test holds the figure). The named reader for numbers two and three is the session's merge report. No test proves the cost of numbers one, two and three yet (not pinned). Number four's cloud case has a test (`CLOUD_NA`).

## Checks

`lint/test_pace_numbers.py` runs the reader as a subprocess and compares its two lines. Its cases:

- test_overlapping_agents_give_most_at_once_two_and_trailing_idle
- test_back_to_back_agents_with_a_gap_count_the_gap_as_idle
- test_task_named_spawn_starts_a_span_like_agent
- test_spans_are_clipped_at_start_and_end_and_outside_spans_are_not_counted
- test_agent_with_no_end_notice_runs_to_end_and_is_marked_still_running
- test_shell_command_notice_is_ignored
- test_resumed_agent_reopens_only_after_a_send_that_follows_its_end
- test_refused_spawn_starts_no_span
- test_quoted_notice_and_comment_openers_in_text_do_not_end_or_break_parsing
- test_unreadable_file_prints_one_unknown_line
- test_empty_file_prints_one_unknown_line
- test_window_with_no_record_in_it_prints_one_unknown_line
- test_window_with_records_but_no_agent_prints_zero_agents_and_the_whole_window_idle
- test_window_starting_before_the_first_record_counts_only_from_the_first_record
- test_window_ending_after_the_last_record_counts_only_up_to_it
- test_window_inside_the_covered_span_prints_the_plain_line
- test_window_touching_the_covered_span_prints_one_unknown_line
- test_window_clear_of_the_covered_span_prints_one_unknown_line
- test_failed_notice_ends_a_span
- test_killed_notice_ends_a_span
- test_send_that_failed_with_is_error_does_not_reopen_a_span
- test_send_that_failed_with_success_false_does_not_reopen_a_span
- test_end_notice_after_end_clips_the_span_and_is_not_still_running
- test_idle_minutes_are_floored_not_rounded_up
- test_window_time_without_a_utc_offset_exits_with_an_argument_error
- test_foreground_agent_span_ends_at_its_result
- test_second_end_notice_without_a_send_extends_the_span
- test_attachment_only_notice_ends_a_span
- test_notice_in_queue_user_and_attachment_counts_once
- test_compaction_summary_quote_does_not_end_a_resumed_span (fails when summaries count)
- test_invalid_utf8_at_the_end_prints_one_unknown_line (bytes at the end only)
- test_overhang_under_one_minute_prints_no_note
- test_overhang_of_61_seconds_prints_one_minute_note
- PaceNumbersWorkflowTests.test_agents_of_two_workflow_runs_count_and_overlap
- PaceNumbersWorkflowTests.test_workflow_agent_counts_beside_an_agent_tool_agent_counted_once
- PaceNumbersWorkflowTests.test_workflow_call_with_no_workflows_folder_counts_no_agent
- PaceNumbersWorkflowTests.test_unreadable_workflow_agent_file_prints_one_unknown_line
- PaceNumbersWorkflowTests.test_half_written_last_line_of_a_workflow_agent_ends_its_span_at_the_last_whole_line
- PaceNumbersWorkflowTests.test_first_line_of_a_workflow_agent_not_utf8_prints_one_unknown_line
- PaceNumbersFixtureControlTests.test_fixture_carriers_parse_through_the_shared_readers (the fixture control)

## Limits

- The reader counts agents of one session's transcript. A lane run as another session is not seen.
- A running Workflow agent counts only up to its last record, and never as `still running`: during a long tool call the time since that record reads as no agent running.
- A Workflow agent's span is one span. A pause inside it counts as running.
- The foreground-agent shape is not in the one real transcript measured, where all launches were async. Its span rule rests on `test_foreground_agent_span_ends_at_its_result` alone.
- A line that is not valid JSON is skipped without a note.
- The reader gives the idle minutes only. The reason for them is still written by the session.
- The cloud path is not built. A cloud session's transcript is not read.
- No CI step (`.github/workflows/checks.yml`) runs `lint/test_pace_numbers.py` yet.
- No case proves that no file is written. That case is owed.
- A `completed` notice that says the agent "is waiting on its own background work" ends its span (`ENDING_STATUSES`). The gap to that agent's next SendMessage counts as no agent running, unless a later end notice, with no SendMessage between, moves the close to it. Whether the agent worked in that gap is unmeasured, so "minutes with no agent running" can read high and "most at once" low. Measured Nov 25 2026: 41 such notices in one session transcript.

Kind: process
Home: lint/pace_numbers.py
