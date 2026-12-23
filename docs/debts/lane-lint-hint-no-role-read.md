# Lane lint printed the build command with no role read

- **What.** Moot since the batch runner role was retired (ruling `own-eliminate-batch-runner`, owner, 15:04 CST Dec 22, 2026): the hint prints the `--build --own` command, which any session may run on its own pull requests, so no role is read. This record stays only until its file is deleted in a change of its own, because the debt close check reads a Retire from main.
- **Where.** `combine_hint` in `merge/merge.py`.
- **Decision.** `session-tiers`, Merge duties.
- **Retire.** `merge/test_combine_train.py::BuildNeedsOwn` shows that a build with no `--own` is refused.
