"""Adds the owner's ruling on q_max's copied hook to decision copied-lists-fail."""
p = "docs/decisions/copied-lists-fail.md"
s = open(p, encoding="utf-8").read()
mark = "Rule `building-one-home-per-capability` says each shared thing has one home"
assert s.count(mark) == 1
new = ("owner, 2026-12-25 03:58 CST, typed \"approved\" on page item 1397, under the quoted option \"Yes (recommended if you no "
       "longer use Codex there). Gain: one current hook everywhere. Lose: a Codex session could move q_max's local main by "
       "mistake.\": compassdc/q_max stops carrying its own copy of `githooks/main-ref/reference-transaction`, which his ruling "
       "there of 2026-10-03 had kept. Nothing in this repo installs that hook in a child: `hooks/session_start.sh` only checks it, "
       "and only in a checkout that holds `githooks/main-ref/install.sh`. So q_max's own start script takes the hook from the "
       "claude-settings checkout at each start. With no checkout it prints a line and leaves an armed hook alone. `lint/find_copies.py` "
       "finds such a copied file.\n\n")
open(p, "w", encoding="utf-8").write(s.replace(mark, new + mark))
