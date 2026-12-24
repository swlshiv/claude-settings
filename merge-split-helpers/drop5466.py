"""Finish the merge of slice F into the last split, after port5446.py THEIRS ran.
Every conflict left is one where their side (slice F) replaces text that this branch only moved or re-pointed: take their side."""
import re


def edit(path, f):
    t = open(path, encoding="utf-8").read()
    new = f(t)
    assert new != t, path + " did not change"
    open(path, "w", encoding="utf-8").write(new)


def theirs(t):
    return re.sub(r"<<<<<<< [^\n]*\n.*?^=======\n(.*?)^>>>>>>> [^\n]*\n", lambda m: m.group(1), t, flags=re.S | re.M)


edit("merge/merge_confirm.py", theirs)
edit("merge/test_merge_records.py", theirs)
edit("hooks/guard_stream.py", lambda t: theirs(t).replace("read from build_parser() in merge/merge.py: -C", "read from build_parser() in merge/merge_args.py: -C"))
edit("merge/merge.py", lambda t: t.replace("stale_merge_text = _cn.stale_merge_text\n", ""))
edit("merge/test_merge_split_loader.py", lambda t: t.replace('"stale_merge_text", ', ""))
edit("docs/decisions/merge-split-by-family.md", lambda t: t.replace("`merge/merge_confirm.py`, `_cn`, 7 names", "`merge/merge_confirm.py`, `_cn`, 6 names"))
