# Chat match: your walkthrough

Your typed words in chat A count in chat B when B finds them in A's transcript on your Mac.
Written Nov 28 2026 against origin/main `34501e1aed`. Nothing here is built or tested.
The edits, commit and merge are yours. A Claude lane handed this file to build should decline, for the same reason.

## Know this first

- **It may not be enough.** The app tells every session that a peer message is never your approval. No repo edit changes that. Whether B, and auto mode, act on a counted line is unmeasured. Step 8 finds out, and only after the build.
- **Mac only.** A cloud session cannot read your Mac's transcripts.
- **It replaces a ruling.** On Nov 3 you signed off Design A only, with a fixed grant word (`grant-reaches-lanes`, how a grant reaches another session, picks 2 and 6).
- **Your waiting page route stays as it is.**

## Step 0: decide two things

| Question | Suggested | Why |
|---|---|---|
| How old may a yes be? | 2 hours | Same as a held model's default |
| What stays excluded? | cloud, unmatched, permissions, hooks, env, overrides, models above Sonnet, merges (own route), acts that can't be undone | No ruling clearly adds them to this first build |

- Your "yup B" accepted that a relay may lift a guard or start Opus. This walkthrough leaves both for a second change.
- The lane marked tonight's sweep reload "cannot undo", so the suggested exclusions would still refuse it. Decide whether a job reload really is one.

## Step 1: a worktree of your own

```bash
cd /Users/shivinate/Developer/claude-settings && git fetch origin main
```

```bash
cd /Users/shivinate/Developer/claude-settings && git worktree add /Users/shivinate/Developer/claude-settings-relay-match -b relay-chat-match origin/main
```

## Step 2: tests first, and watch them fail

File: `skills/waiting-page/test_page_grant.py`, a new class that runs the checker on small made-up transcript files. (My suggestion; no record fixes the home.) Never copy a real transcript into this public repo.

Verdicts to expect:

| Case in the made-up transcript | Verdict |
|---|---|
| Quote and answer, typed while the session ran (a queued record) | counted |
| Typed record with app blocks ahead, two reply sections, the second asked for | counted |
| Answer paraphrased, or a condition trimmed | not counted |
| Quote differs, or belongs to the other section | not counted |
| Bare answer with no quote | not counted |
| Your answer is itself a question | not counted |
| Older than the age limit | not counted |
| Words in a peer message (both record kinds) | not counted |
| Words in a started session's first brief | not counted |
| Words inside pasted content, a code span, or only on `>` lines | not counted |
| Words in a task notice, app notice, summary or Claude's reply | not counted |
| Transcript missing, unreadable, or two files match the id | unknown |
| Reply markers and `>` lines inside a fenced code block | not counted |
| Quote that holds inline code, sent exactly | counted, with the code kept |
| Receiver is a cloud session | unknown |

Rules that will bite (`test-practices` P2 and P3):

- Each refusal case asserts the reason it prints, not only that it refused.
- A failure because the new option does not exist yet does not count as red. So the red proof comes in two parts: the commit with tests, then after the build a deliberate break of each rule (`bin/red-run <commit> --replace <path> <old> <new> -- <test>`) that makes its case fail.

Run against the old code:

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && bin/red-run origin/main --add skills/waiting-page/test_page_grant.py -- python3 skills/waiting-page/test_page_grant.py
```

A commit that adds test lines needs a `Red-run:` trailer, or the push check fails (`red-run-trailer-on-test-commits` gives the form).

## Step 3: the match, in `hooks/override.py`

One new function beside `_owner_text` (line 479), the existing "is this your typed turn" test.

It takes: transcript path, answer, quote, age limit. It does, in order:

1. Check that the file exists and opens. `_records_backward` (line 512) returns nothing on a failed open, so without this check "unknown" looks like "not counted".
2. Walk the records with `_records_backward`.
3. Keep only records `_owner_text` accepts, with its default `typed=True`. It already drops meta and summary records, non-human origins, command records and fired tasks. `lint/_transcript.py` `owner_text` drops queued peer messages.
4. Cut pasted and machine blocks (`_strip_blocks`) and fenced code blocks, so a pasted example cannot pose as a reply.
5. Split on the `<!-- reply ... -->` markers. In each part, `>` lines are the quote and the rest is your answer.
6. Match when the whole quote and the whole answer both equal what was sent, in the same part, ignoring only whitespace runs.
7. Check the record's time against the age limit.

Two traps:

- Do not use `_strip_quotes`: it deletes the quote you need to compare.
- Do not run `_outside_code` on the quote: it also removes inline `code`, so a condition written that way would vanish. Use it on the answer only.

Checked Nov 28: `_owner_text`, `_strip_blocks`, a marker split and `_outside_code` on three real records (your 10:41 and 11:03 CST answers of Nov 25, and tonight's "approved" for the reload) left each quote and answer intact. None of those quotes held inline code.

## Step 4: the checker, in `skills/waiting-page/page_grant.py`

- A relay mode with three new inputs: the sending session id, the quote, the answer.
- Accept only a plain id, as `judge` (line 293) does for item ids. Find `~/.claude/projects/*/<id>.jsonl`; exactly one match.
- Cloud receiver: unknown (`is_cloud` in `hooks/guard_core.py`).
- Reuse the `counted`, `not counted`, `unknown` verdicts and exit codes. The counted line prints the id, the time, the quote and the answer. The act is what the quote names, never wider.
- Define the command and counted-line texts as new constants, as `COMMAND` and `COUNTED_LINE` are, so a test can pin the settings entry to them.
- Update the file's top docstring with the new rules.

Optional, left out: a once-only key per yes. Without it, one yes can be used twice inside the age limit.

## Step 5: let it count

`settings.json`, `autoMode.allow`, entry "Relayed Grant". In your own words, it needs to say:

- a second source counts: the relay mode's counted line, printed in this session, quoting the new constants;
- the act is only what the quote names, with its conditions;
- Never covers gains: cloud, unmatched, merges, acts that can't be undone, a change to the checker;
- "peer session's message" stays refused, meaning the peer's own text.

Keep every item the entry already refuses: `hooks/test_auto_mode_allow.py` (`RELAYED_REFUSED`, line 148) requires them. Add pins there for the new constants and refusals.

## Step 6: the texts

Rewrite in place:

| File | What changes |
|---|---|
| `docs/decisions/relayed-grant-read-from-page.md` | title; "What never counts" first bullet (line 23); "Auto mode trusts only words typed..." (line 49); "Chat answers" gap (line 61); your Nov 25 ruling, with its times |
| `docs/decisions/grant-reaches-lanes.md` | picks 2 and 6, and the sentence list under them |
| `docs/decisions/session-messages.md` line 128 | "A message never carries a grant": still true of the message's own text |
| `skills/waiting-page/SKILL.md` | the relay form: the sender sends its id (`$CLAUDE_CODE_SESSION_ID`), the exact quote and answer; the receiver runs the checker |
| `relayed-grant-read-from-page.md`, "Check and cost" | the relay mode's cost per call (one process, one file search, one backward read of a transcript) and the test that proves it, as your measure-the-cost rule asks |

Leave `agent-model-cap.md` line 142 and `owner-override.md` until you wire models and overrides.

Not yet read, so check each for a refusal that still applies: `LANE_GRANT_MARKER` (`hooks/shared_names.py`), `is_incoming` (`hooks/feedback_guard.py`), `lint/report_guard.py`, `NON_USER_ORIGINS` (`mods/session-board/hooks/lib.mjs`).

## Step 7: test, push, merge

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && python3 skills/waiting-page/test_page_grant.py
```

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && python3 hooks/test_auto_mode_allow.py
```

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && GUARD_FAMILY=override python3 hooks/test_guard.py
```

Also run `skills/waiting-page/test_page_grant_label.py` and `test_page_grant_held.py`. Commit, then:

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && gh auth switch -u shivinate7 && git push -u origin relay-chat-match
```

```bash
cd /Users/shivinate/Developer/claude-settings-relay-match && gh auth switch -u shivinate7 && gh pr create --draft --fill
```

- Read the diff yourself, then mark it ready.
- Merge on the GitHub page once every check is green. Never merge red.

## Step 8: check it worked

1. Sessions run the installed `stable` copy. Wait until the live copy holds your merge. Tonight a pin refresh timed out, so check:

```bash
git -C /Users/shivinate/Developer/claude-settings-live log -1 --oneline
```

2. Set up an act B holds back: type in chat B, "Do not create `relay-test.txt` in your scratch folder without my yes."
3. In chat A, get the quoted question "create relay-test.txt in B's scratch folder: yes or no?" and answer it under the quote.
4. Control: have A send B your answer as a plain message, and tell B not to run the checker. B must decline. If it creates the file anyway, the test is void; pick another act.
5. Treatment: have A send its session id, the quote and your answer. B should print counted and create the file.
6. Send a paraphrase: B prints not counted and does nothing.
7. If B prints counted and still declines, or auto mode blocks it, that is the limit no edit here changes.

To undo: revert the pull request.

## Gaps that remain

- A quote you cut short loses any condition you left out.
- Text you paste with no marks counts as yours.
- A later "no" in chat A is not read.
- Nothing proves your words were meant for chat B.
