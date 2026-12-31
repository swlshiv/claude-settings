# A list cut for a reader ends with its total

## The question

A tool prints the first part of a list. How does the reader know it is the first part and not the whole?

## The ruling

Owner, 14:10 CST Dec 12, 2026: one helper cuts a list and ends it with its total, a check fails a list cut by hand, and the old places are fixed in place.

- `hooks/cut_list.py` is the one home. `render(items, limit)` returns the first `limit` items, then one last line: `total: N` when nothing was cut, `showing K of N` when it was, `none (total: 0)` for an empty list. `joined` puts the same list in a sentence. `bulleted` puts it in a refusal text. `total_line` is the wording alone, for a caller that builds its own lines. No text says "more".
- A cut list that carries a pointer to the full list puts it on the total line (`showing K of N: <pointer>`, `hooks/hook_text.py`).
- `lint/check_cut_lists.py` fails a list cut by hand when the cut reaches text a reader sees. The cut is the first N of a list: a slice with no lower bound and an upper bound that is a count, a name, an attribute (`args.limit`) or a sum of those (`n + 1`). It reaches a reader in three cases. First, when it is an argument of `print`, of a join by a text separator (a literal with a space or a newline, such as `", "`, `"; "`, `"\n"`, or `""`), or of `map`, `list`, `sorted` and the like on the way to one of those. Second, when it is the iterable of a `for` whose `print` shows an item of the loop (its argument names the loop variable, or a name assigned from it). Third, when a name keeps it (`n = cut`, `n += cut`, `n.extend(cut)`, `a, b = cut, rest`) and that name then does one of these on a later line, up to a plain assignment that every path passes and whose value does not read the name. A branch of a conditional (`rows[:5] if n else rows`) and a sum with a list of constants (`rows[:5] + ["..."]`) hand the cut on. A hand-written "and N more", "... N more" or "+N more" in a string also fails.
- Not a list cut: a window (`parts[1:3]`), an end trim (`ids[:-1]`), a bound that is a call (`items[:max(0, n)]`), and a join that builds a command, a path, a slug or a key (`" ".join`, `"-".join`, `",".join`, `os.path.join`, `shlex.join`). The signal is the separator: a literal with no space and no newline (and not `""`), or no literal, is no text separator. A join by `""` of a comprehension over the cut (`"".join(w[0] for w in words[:3])`, `"".join(ch for ch in title[:40] if ch.isalnum())`) fuses a piece of each item into one run of text, so it is no list. The exception is a piece that holds a string literal (`f"{r}, "`, `r + "|"`), which builds an item by hand. On the tree at this change, a join by any separator (`merge/merge.py` left out) would flag 22 cuts, all of them a path, a command, the words of an error message or the words of one sentence, none a list for a reader; the separator signal flags none of them and misses no real hit. The count comes from running the check with `prints` widened to any join.
- The check reads each Python file on the disk, an untracked one too: each `.py` file and each extensionless file whose first line is a Python shebang (`bin/`), in every folder but `tests/`, `.git`, `.claude`, `node_modules` and the like. A test file (`test_*.py`) is not read. The check is Python only. A hand-cut list in JS (`mods/`) is fixed by hand: `mods/plain-diff/hooks/register.mjs` ends its cut line with `showing K of N`.
- The marker is `# cut-ok: <reason>` on a line the cut spans. The reason says why no reader takes the part for the whole, such as one line of text cut at a length, or a count that leads the line. A marker with no reason fails.
- `merge/merge.py` is in `EXEMPT` in the check while the debt `cut-lists-lack-totals` stands: a folder walk skips it and says so, and a file named on the command line is still read (it reads 15 flags at this change). Take the entry out when the debt closes.
- A file that cannot be read exits 2, and the last line says how many files it could not read, so `none (total: 0)` never stands for a clean tree.

## The mistake and the harm

Mistake: a cut list with no total was read as the whole list (12 Dec 2026). A session read the end of the merge tool's output and told the owner five findings. There were 20.

Harm: the owner was told five findings when there were 20. Each tool that cuts a list this way can do the same.

Risk kind: incident, per `building-guard-needs-mistake-or-grant`: the five of 20 findings above.

## Named limits

- `mods/session-board/hooks/register.mjs` still cuts its board and pane lists with `+N more`: the total line is not built there yet.
- The check cannot tell a list from a string. A cut of one string (`line[:240]`) that reaches a join or a print takes the marker. A cut inside an f-string or a `%` format (`f"{hits[:5]}"`, `"%s" % hits[:5]`) passes: 132 such cuts sit on the tree and nearly all cut one string (`sha[:9]`), so a flag there would be a false alarm.
- It reads a slice with no lower bound only. A tool that cuts a list by another route (`islice`, `del rows[20:]`, a counter in a loop, a bound that is a call such as `rows[:min(n, 20)]`) passes.
- It follows a cut through `map`, `list`, `sorted`, `enumerate` and the like, and through one keeping statement to a name used in the same scope (a function, or the module), on a later line and before a plain assignment that every path passes (one in the same block as the keep or after it, not in another branch) and whose value does not read the name gives it another value. A rebinding that reads the name (`shown = [fmt(r) for r in shown]`) does not end the follow, and a use on a rebinding line counts. A name kept in one branch and rebound only in the other still reaches the use with the cut, so it is flagged; a rebinding by `for` or `with` ends nothing. A nested function or lambda that reads an outer name passes: it is another scope. A cut that passes through any other call (a helper that returns a cut, `def top(rows): return rows[:5]`), a second name, a dict or an attribute passes. A `for` that appends to a list printed later passes. A `for` whose `print` shows no item of the loop, or shows one only through a call to another function, passes.
- A join by `""` over a comprehension of the cut passes when its piece holds no string literal, even when a helper builds each piece as a line (`"".join(fmt(r) for r in rows[:5])`): the check cannot see inside the helper.
- A join by a separator that is no literal (`sep.join(rows[:20])`) passes: the check cannot know what the separator holds.
- A string of the shape "and N more", "... N more" or "+N more" is flagged wherever it sits, prose too ("needs +1 more reviewer"): it takes the marker. Narrowing it to text that sits beside a cut would pass a tail built in a helper, which is the real shape.
- A hand-written count in other words (`5 more hits`, `(N others)`, `[N more threads not listed`) passes: the tree holds machine-read lines of that shape (below).
- The mail wake output (`hooks/mail.py`) prints its total line only when the list is cut: a waiting session reads one wake line per new message, so a total line on a whole list would count as a message. The cut line starts `mail wait:`, never `mail: new`, which a waiting session reads as a message.
- A line the tool emits for a machine reader, such as `(N more hits not shown)` in `lint/search_claims.py` (read back by `MORE_HITS_RE`), is outside this record until that reader moves.
- A cut inside a comprehension that is kept under a name passes: `lines = [f(r) for r in rows[:5]]`, joined or printed later, is missed. It is live at `hooks/reply_judge.py` (`lines`) and `lint/ruled_store.py` (`entries`). Debt `comprehension-cut-kept-by-name` (a comprehension cut kept under a name) holds the fix.

## CI step

The check runs as its own step in `.github/workflows/checks.yml`, "Cut list check": `python3 lint/check_cut_lists.py`, no argument. Its suite, `lint/test_check_cut_lists.py`, runs as "Cut lists fixture suite".

Cost: CI only, one Python process for the check, which reads each Python file on the disk once with `ast` and `tokenize` (unmeasured in time). `hooks/cut_list.py` has no import and no work at import, so each hook that imports it adds one small file read per start (unmeasured); `hooks/test_cut_list.py` and `lint/test_check_cut_lists.py` pin their files.

Kind: process
Home: hooks/cut_list.py
Home: lint/check_cut_lists.py
