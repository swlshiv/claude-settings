# One shared parser, not four claim tools

## The ruling

One shared parser in claude-settings numbers every repo's records, in two shapes: the number in frontmatter, or in
frontmatter and the filename. Each repo keeps a config file in its own tree. The heading format is retired, and a config
that asks for it is refused (owner 66d, "Yes, remove", 11:51 CST Dec 3, 2026; owner, 00:53 CST Dec 4, 2026, q89, "already ruled on, have banchi coordinator confirm the move is done on its side and then delete from claude settings"). A repo may move its own records to a shared format in its own lane; banchi did, in PR 1189, merged 06:45 CST Dec 4, 2026. No existing record is ever renumbered. `stamp.mjs --check` refuses a renamed numbered record. It passes one rename: the
same kind and number, paired by git as a rename, from a file name over 32 characters to one of 32 or fewer
(ruling `own-long-names-and-hook-paths-refuse`). `actions/stamp`
names no repo: it describes record shapes, config fields and a contract. The merge tool gets no
setting that names a repo's own claim command. A behavior that only one repo needs
becomes a config field with a generic name, or the engine drops it. A shape that no config field can state
without naming one repo goes to the owner as a question. Do not guess a third format into `stamp.mjs`.

Reason: a parent that holds one repo's facts goes stale when that repo changes. A shared engine also re-checks a
tree after a rejected push, which four separate tools do not.

- Read each config field (`numbering`, `cite.template`, `regenerate`, `unclaimed`, `cite.glossFirstUse`, `cite.stemLines`, `pathCite`, `filenamePad`) from the repo's own claim tool. Never
  guess one. A gloss in `cite.template` comes from the config only.
- A number is never reused.
- The action runs mode `check` only, with `contents: read`. No workflow writes to the default branch. The claim
  runs before the merge, on the pull request branch, in `merge/merge.py`. A head that holds a Record-claim stops the merge when its base is not the default branch (sweep row `claim-off-default-base`). A pending record on the default branch
  fails `check`. The fix is any pull request through the merge tool.
- Other repos adopt the stamp and the merge tool, each in its own session.

Kind: process
Home: rule:git-slug-then-claim-number
Home: actions/stamp/stamp.mjs
