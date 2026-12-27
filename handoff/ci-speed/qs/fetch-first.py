"""The printed delete line fetches the branch first (review note F2 of pull request 5879), and note F1."""
FETCH = "git fetch origin +<name>:refs/remotes/origin/<name> && "


def swap(path, old, new):
    text = open(path, encoding="utf-8").read()
    assert text.count(old) == 1, (path, text.count(old))
    open(path, "w", encoding="utf-8").write(text.replace(old, new))


swap("hooks/guard_push_delete.py",
     '    "Remedy: push the branch to `archive/<name>` first and join the delete to that push with `&&`: "\n'
     '    "`git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>`; "\n',
     '    "Remedy: push the branch to `archive/<name>` first and join the delete to that push with `&&`: "\n'
     '    "`' + FETCH + 'git push origin origin/<name>:refs/heads/archive/<name> "\n'
     '    "&& git push origin --delete <name>` (the fetch, so that no newer commit is lost); "\n')
swap("tests/guard/s43886-delete-needs-archive-copy.py",
     'DELARC_LINE = ("git push origin origin/<name>:refs/heads/archive/<name> "\n',
     'DELARC_LINE = ("' + FETCH + '"\n               "git push origin origin/<name>:refs/heads/archive/<name> "\n')
swap("docs/decisions/archive-then-delete-join.md",
     "`git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>`.",
     "`" + FETCH + "git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>`. "
     "The fetch comes first because the push sends the local copy of the branch, and an old copy would leave newer commits out.")
swap("docs/decisions/scratchpad-owner.md",
     "Each remedy points at the folder with constant text and prints no id and no path.",
     "The remedies of the overwrite and run refusals point at the folder with constant text and print no id and no path.")
