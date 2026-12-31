# Each pull request says done or what is left: the merged plan

Refuter: refuter claude-opus-5-6, 2026-12-30, revise (run a8a73fa1675d37791). It read the first draft, not this text; its changes are in this text.

Step `step-state-reads-live`. The ruling: decision `stalled-steps`, "Each pull request says done or what is left". This file replaces the four raw reports in `plans/step-closing-2026-12-30.md` on the record branch. Where they differ, the refuter fixes and card 1467 option e stand.

## Task

Owner, 2026-12-30 19:10 CST, card 1467, option e: "The brief carries the exact line, a pull request without it is refused, the next page save closes the step or files the rest, and agents judge today's backlog once." Accepted loss: "A wrong done that the reviewer misses closes a step, and a step shows doing only once its pull request is open." Triage stays the only writer of the roadmap: no CI job writes steps. Build the smallest correct slices, record first.

## Settled conflicts

- The close runs at the next page save. No CI job.
- One `Step:` body line carries the outcome. No `Left:` line. The `Step:` commit trailer is retired when the close is built.
- Three forms: `done`, `left`, `none`. `left` reads `blocked` and names who holds the rest: `session`, `owner` or `trial`. A `session` one stays on the ready list.
- "Being worked" means an open pull request has a `Step:` line for the step. A lease does not count.
- A revert reopens nothing (note `revert-reopens-no-step`).

## Slices, in order

1. **Record.** Pull request 6138.
2. **One reader of the line, and `settle`.** New `skills/roadmap/step_line.py` parses the lines. `skills/roadmap/build.py` gets `settle`. No caller changes yet.
   - Reuse: `last_paragraph` or `body_paragraphs` in `lint/check_silent_undo.py` for the body, `step_statuses` or `step_files_at` in `lint/ruled_store.py` for the ids, `rest_get` and its page loop in `build.py` for GitHub.
   - `settle` reads pull requests merged into the default branch, changed since a saved mark, oldest merge first. The mark is one file on the record branch. It starts at the merge of slice 4.
   - A step records each pull request it took, so a repeat changes nothing.
   - `done` sets `done` and writes `Done check green on main: #N`, which `done_without_check` reads. `left` sets `blocked`, and replaces an earlier wait. `ready_steps` lists a `left session` step. A `done` on a feel step with no device trial (`build.py device_check`) sets `blocked`.
   - A `done` does not close a step that holds a wait from another pull request, unless it says `covers #N`. This also catches two pull requests open at once.
   - A step with `parts` closes when each part is done and it holds no wait.
   - A merged pull request that names a step in its branch or title and has no valid line is listed.
   - A step file with uncommitted edits is skipped. A failed read changes no step. Both keep the mark.
3. **The export commit calls `settle`.** `export_page.py commit_copies`, before the clean-copy early return, on the push path only, as pull request 6129 does; a captured mail settles nothing. The status file is built from the new tree. This waits for 6129. `store_write.py` is added when this repo moves to the hosted page.
4. **The refusal and the line in the brief.** `merge/merge_ready_pass.py draft_step` refuses as the record lists, with `step_line.py`. The `none` refusal says to ask triage to file a step. `brief_from_step.py`, the lane brief template, the pull request template and `agents/reviewer.md` carry the line. This lands after slice 3, so no line is demanded before it is read.
5. **Doing is read, not typed.** The open-pulls reader keeps each body's `Step:` lines. `doing` comes from them, is written to no step file, and goes into the status file. A stored `doing` with none reads `todo`. This waits for pull request 6134, which reads live pull requests for the page. The stalled-step lines and `merge_lost_work.py` move to the derived value.
6. **Retire the old proof of done.** The status drift row, the "landed, waiting for triage to close" row, `unlaned`, `ready_steps` and `idle_lanes` stop reading a `Step:` trailer or a merged branch as done. `step_trailers` and `landed_marks` go with them. The "waiting for a device trial" row reads `landed_marks` today, so it moves to the new record first. `skills/roadmap/SKILL.md`, the operating model and `GLOSSARY.md` change with the slice that makes each sentence true.
7. **Backlog.** Read-only agents judge each `doing` step into done or left, with the commit. A second agent tries to refute each done. Triage files them.

## Checks

Each code slice shows a red case first. Slice 2: one case for each line form, `covers`, `parts`, a repeat and a failed read. Slice 3: one export yields one commit with the step and the status file. Slice 4: each refusal goes red; `none` on a non-lane branch and a repo with no roadmap pass. Slice 7: no step file reads `doing` without an open pull request.

## Cost

No timer, new process or log. Each ready: one fetch and one search of the step files. Each export: usually one GitHub read. A test pins both.

## Unknown

- Whether each page writer holds a GitHub token. With none, the close prints unknown and changes nothing.
- Steps of another repo close by hand.
