# A draft that edits a shared test fixture skips the moved prose judge cases

**What.** The prose judge split (PR 5085, decision `merge-split-by-family`, the merge tool's family split) moved the prose judge cases out of `merge/test_merge.py` into `merge/test_merge_prose_judge.py`. The moved classes still take their fixtures from `merge/test_merge.py` (`put`, `record`, `put_base_config`, `head_takes_base`, `Env`). The draft run narrows an edited `merge/test_merge.py` to the classes of that one file, so a draft that edits only such a fixture runs no moved case. Before PR 5085 an edit to each of these five reached `ProseJudge` and `ProseJudgeVerdicts`. Since PR 5085 it reaches neither. The merge queue still runs the moved cases on Linux, in two shards (`checks-merge-git` and `checks-merge-git-2`). On Windows the merge queue runs shard 1 of 10 only (`checks-windows-merge`). Shards 2 to 10 run on scheduled and manual runs only. Each further family split that moves cases to a new file takes them out of the draft's reach.

**Evidence.** This prints the prose judge classes that an edit to `put` reaches, at the revision its last word names. `HEAD` prints `[]`. `3e43c5c3ade^1`, the main tip before PR 5085 merged, prints both names.

```
python3 -c "import ast,subprocess,sys; sys.path.insert(0,'hooks'); import mutate_guard as m; s=subprocess.check_output(['git','show',sys.argv[1]+':merge/test_merge.py'],encoding='utf-8'); d=next(n for n in ast.parse(s).body if getattr(n,'name','')=='put'); print(sorted(c for c in m.reached_test_classes(s,{d.lineno}) if c.startswith('ProseJudge')))" HEAD
```

**Where.** `.github/scripts/touched-tests.py`, the draft run's selector. `merge/test_merge_prose_judge.py` is a `HEAVY` suite there and in `PLAIN_HEAVY`, so the Linux and Windows legs run it, whole, only when the draft edits that file. The class units come from `merge/test_merge.py` alone (`CLASS_UNIT_SUITE`), and `reached_test_classes` in `hooks/mutate_guard.py` lists only classes of the one file it is given. `REACHED_SUITES` lists no prose judge suite.

**Decision.** `draft-until-reviewed` (every PR opens as a draft, and a draft runs the lint jobs and the touched tests).

**Retire.** A draft run whose only edit is a fixture in `merge/test_merge.py` runs, on the Linux and Windows legs, the moved classes that the fixture reaches, or the whole of `merge/test_merge_prose_judge.py`. A new case in `lint/test_touched_tests.py` edits `put` and checks each of the two legs: it lists the classes `ProseJudge` and `ProseJudgeVerdicts`, or it lists that file whole.
