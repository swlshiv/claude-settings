# A list cut for a reader ends with its total

## The question

A tool prints the first part of a list. How does the reader know it is the first part and not the whole?

## The ruling

Owner, 14:10 CST Dec 12, 2026: one helper cuts a list and ends it with its total, a check fails a list cut by hand, and the old places are fixed in place.

- `hooks/cut_list.py` is the one home. `render(items, limit)` returns the first `limit` items, then one last line: `total: N` when nothing was cut, `showing K of N` when it was, `none (total: 0)` for an empty list. `joined` puts the same list in a sentence. `bulleted` puts it in a refusal text. `total_line` is the wording alone, for a caller that builds its own lines. No text says "more".
- A cut list that carries a pointer to the full list puts it on the total line (`showing K of N: <pointer>`, `hooks/hook_text.py`).
- `lint/check_cut_lists.py` fails a list cut by hand: the first N of a list (a slice with a name or a count for its upper bound) that feeds a `join` or a `print`, a `for` over one that prints, and a hand-written "and N more". A window (`parts[1:3]`), an end trim (`ids[:-1]`) and a join by space, slash or dot (a phrase, a command or a path) are no list cut. A test file is not walked.
- The marker is `# cut-ok: <reason>` on the line. The reason says why no reader takes the part for the whole, such as one line of text cut at a length. A marker with no reason fails.
- `merge/merge.py` is held in `HELD` in the check until its own change lands. Take the entry out then.

## The mistake and the harm

Mistake: a cut list with no total was read as the whole list (12 Dec 2026). A session read the end of the merge tool's output and told the owner five findings. There were 20.

Harm: the owner was told five findings when there were 20. Each tool that cuts a list this way can do the same.

Risk kind: incident, per `building-guard-needs-incident`: the five of 20 findings above.

## Named limits

- The check cannot tell a list from a string. A cut of one string (`line[:240]`) takes the marker.
- It reads a slice with no lower bound only. A tool that cuts a list by another route (`islice`, `del rows[20:]`, a counter in a loop) passes.
- The mail wake output (`hooks/mail.py`) prints its total line only when the list is cut: a waiting session reads one wake line per new message, so a total line on a whole list would count as a message.
- A line the tool emits for a machine reader, such as `(N more hits not shown)` in `lint/search_claims.py` (read back by `MORE_HITS_RE`), is outside this record until that reader moves.

## CI step needed

The check runs as its own step in `.github/workflows/checks.yml`: `python3 lint/check_cut_lists.py`, no argument. Not added yet: that file is left alone in this change.

Cost: CI only, one Python process for the check, which reads each tracked `.py` file once with `ast` and `tokenize` (unmeasured). `hooks/cut_list.py` has no import and no work at import, so each hook that imports it adds one small file read per start (unmeasured); `hooks/test_cut_list.py` and `lint/test_check_cut_lists.py` pin their files.

Kind: process
Home: hooks/cut_list.py
Home: lint/check_cut_lists.py
