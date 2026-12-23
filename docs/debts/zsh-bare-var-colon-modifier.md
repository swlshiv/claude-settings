# zsh reads `$NAME:` as a modifier and cuts the value

**What.** In zsh, a bare `$NAME` followed by `:` and a letter reads the letter as a modifier and cuts part of the value. `V=refs/heads/x; echo $V:refs/y` prints `refs/heads/xefs/y`. `echo $V:reviewer` prints `refs/heads/xeviewer`. The braced form `${V}:refs/y` prints the right value. Checked 2026-12-23 with `zsh -fc` on this Mac. On 2026-12-23 this broke three commands: a git push refspec, and a `merge --fix-check` argument. The tools refused each one, so no wrong write landed. In the Degen repo the same form, joined with `;` and `| tail`, let a branch delete run after its archive push failed. Six branches went with no copy (decision `archive-then-delete-join`, item 1).

**Where.** The Bash tool's shell, which is zsh. No guard rule or check reads a bare `$NAME:` form. The proposed check sits in the Bash rules of `hooks/guard.py`. It refuses, in a zsh session, an unbraced `$NAME` followed by `:` and a letter. Its remedy names the braced form, `${NAME}:`.

**Decision.** `archive-then-delete-join`, whose item 1 names this zsh form as the cause of the Degen loss.

**Retire.** A case in `hooks/test_guard_zsh_var.py` shows that the check refuses `$NAME:refs/...` in a zsh session and allows `${NAME}:refs/...`. The file is not written yet. It must call `unittest.main(`.

Seen: 2026-12-23 x3
