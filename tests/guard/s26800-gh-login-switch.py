# section 26800
FAMILY = "gh-login-switch"
#
# The default gh login is shivinate7; ssemwal-cdc is only for a repo shivinate7 cannot reach (decision
# `act-in-place`). A task's `command` runs on the owner's computer, so a gh command in it runs as whichever
# login that computer has active. The command therefore chooses its login per block: GH_TOKEN, set from
# `gh auth token -u <login>` and scoped to the block. A `gh auth switch` changes the login for every session
# on the computer, so it no longer counts as a choice. A decision is not judged by this rule.

GL_PATCH = ("gh api -X PATCH repos/swlshiv/claude-settings/branches/main/protection/"
            "required_status_checks -f strict=true")
GL_SWITCH = "gh auth switch -u shivinate7"
GL_DOC = "gh-login-main-protection"
GL_TITLE = "Protect main on claude-settings"

# The two accepted forms of a token block. `gh auth token` that fails or prints nothing leaves GH_TOKEN empty, and gh
# then falls back to the machine login, so each form checks the token before its first gh command and stops if it is
# empty. Bash: the check follows the assignment; `exit` leaves only the subshell. PowerShell: one wrapped statement,
# because a pasted `throw` line does not stop the lines after it; PowerShell never takes `exit`.
BASH_CHECK = '[ -n "$GH_TOKEN" ] || exit 1'
PS_WRAP = ("& { $env:GH_TOKEN = (gh auth token -u %s); if (-not $env:GH_TOKEN) { throw 'no token' }; "
           "try { %s } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }")


def bash_block(login, *cmds):
    return "( export GH_TOKEN=$(gh auth token -u %s); %s; %s )" % (login, BASH_CHECK, "; ".join(cmds))


def ps_block(login, *cmds):
    return PS_WRAP % (login, "; ".join(cmds))


def gl(name, expected, mac, ps, carries=(), **over):
    """One task whose `command` is {powershell, mac}, each judged by its own shell's rules. `mac` is bash
    and `ps` is its PowerShell 5.1-safe twin: no `&&`, `||`, `export`, `<<` or `/dev/null`. The steps and
    the Why yours line come from ci_task, the one task builder."""
    item = ci_task(["Open Terminal", "Paste the command below and run it"],
                   **dict({"command": {"powershell": ps, "mac": mac}, "id": GL_DOC, "title": GL_TITLE}, **over))
    wp_write("gh login switch: " + name, expected, "gh-login-switch", item, doc_id=GL_DOC, carries=carries)


def glt(name, expected, login, *cmds, pre=(), **over):
    """One task whose block runs `cmds` as `login`, in the two accepted forms (bash_block and ps_block). The `pre`
    lines go before the block in both shells."""
    head = "".join(line + "\n" for line in pre)
    gl(name, expected, head + bash_block(login, *cmds), head + ps_block(login, *cmds), **over)


# Denies that hold: a gh command with no token login is refused, whatever else the block holds.
gl("today's incident: a branch-protection PATCH with no token login is denied", "deny", GL_PATCH, GL_PATCH)
gl("the refusal names GH_TOKEN, the form to add", "deny", GL_PATCH, GL_PATCH, carries=("GH_TOKEN",))
gl("a switch after the gh line is denied", "deny", GL_PATCH + "\n" + GL_SWITCH, GL_PATCH + "\n" + GL_SWITCH)
gl("a cd then gh pr ready, with no token login, is denied", "deny", "cd x && gh pr ready 5", "cd x; gh pr ready 5")
gl("a switch to ssemwal-cdc before the swlshiv/ settings repo is denied", "deny",
   "gh auth switch -u ssemwal-cdc && " + GL_PATCH, "gh auth switch -u ssemwal-cdc; " + GL_PATCH)
gl("the long form, a switch to ssemwal-cdc before the swlshiv/ settings repo, is denied", "deny",
   "gh auth switch --user ssemwal-cdc && " + GL_PATCH, "gh auth switch --user ssemwal-cdc; " + GL_PATCH)
gl("a switch to a login outside the pair is denied", "deny",
   "gh auth switch -u someoneelse && gh pr ready 5", "gh auth switch -u someoneelse; gh pr ready 5")
gl("a gh command after a semicolon, with no token login, is denied", "deny", "cd x; gh pr ready 5", "cd x; gh pr ready 5")
gl("a gh command after a pipe, with no token login, is denied", "deny",
   "printf '{}' | gh api -X PUT repos/swlshiv/claude-settings/branches/main/protection --input -",
   "'{}' | gh api -X PUT repos/swlshiv/claude-settings/branches/main/protection --input -")
gl("a gh api piped to a parser, with no token login, is denied", "deny",
   "gh api repos/swlshiv/claude-settings/branches/main/protection | jq .",
   "gh api repos/swlshiv/claude-settings/branches/main/protection | ConvertFrom-Json")
gl("a gh api split by line continuations, with no token login, is denied", "deny",
   "gh api -X PATCH \\\n  repos/swlshiv/claude-settings/branches/main/protection/required_status_checks \\\n  -f strict=true",
   "gh api -X PATCH `\n  repos/swlshiv/claude-settings/branches/main/protection/required_status_checks `\n  -f strict=true")
gl("a # inside quotes does not hide a gh command, with no token login, is denied", "deny",
   'echo "# note" && gh api repos/swlshiv/claude-settings/branches/main/protection',
   'echo "# note"; gh api repos/swlshiv/claude-settings/branches/main/protection')
gl("a # after a quote does not cut off a gh command, with no token login, is denied", "deny",
   'echo "x #" ; gh pr ready 5', 'echo "x #" ; gh pr ready 5')
gl("a gh command after a multi-line quoted argument, with no token login, is denied", "deny",
   'gh pr comment 5 --body "first\nsecond"', 'gh pr comment 5 --body "first\nsecond"')
gl("a switch named inside quotes does not count, so the gh command is denied", "deny",
   'echo "gh auth switch -u shivinate7" && gh pr ready 5', 'echo "gh auth switch -u shivinate7"; gh pr ready 5')
gl("a switch named in a # comment line does not count, so the gh command is denied", "deny",
   "# gh auth switch -u shivinate7\ngh pr ready 5", "# gh auth switch -u shivinate7\ngh pr ready 5")
gl("a lone quote in text before a gh command, with no token login, is denied", "deny",
   "echo Don't && gh pr ready 5", 'echo "Don\'t"; gh pr ready 5')

# Allows: a gh command after the token is set, in the form each shell accepts.
glt("a token from shivinate7, then gh api on the settings repo, is allowed", "allow", "shivinate7", GL_PATCH)
glt("a token from shivinate7 with two gh commands, joined by semicolons, is allowed", "allow",
    "shivinate7", "gh pr ready 5", "gh pr list")
glt("a cd line, then the token, then gh, is allowed", "allow", "shivinate7", "gh pr ready 5", pre=("cd x",))
glt("a # open Git Bash line, then cd, then the token, then gh, is allowed", "allow", "shivinate7",
    "gh pr ready 5", pre=("# open Git Bash", "cd x"))
glt("a lone quote in a comment line before the token is allowed", "allow", "shivinate7",
    "gh pr ready 5", pre=("# Don't forget",))
gl("a continued gh api after the token is allowed", "allow",
   bash_block("shivinate7", "gh api -X PATCH \\\n"
              "  repos/swlshiv/claude-settings/branches/main/protection/required_status_checks \\\n  -f strict=true"),
   ps_block("shivinate7", "gh api -X PATCH `\n"
            "  repos/swlshiv/claude-settings/branches/main/protection/required_status_checks `\n"
            "  -f strict=true"))
glt("a multi-line quoted argument after the token is allowed", "allow", "shivinate7",
    'gh pr comment 5 --body "first\nsecond"')
glt("a multi-line quoted body that holds gh text, after the token, is allowed", "allow", "shivinate7",
    'gh pr comment 5 --body "first\ngh pr merge 5\nsecond"')
gl("a lone quote in text after the token is allowed", "allow",
   "( export GH_TOKEN=$(gh auth token -u shivinate7)\n[ -n \"$GH_TOKEN\" ] || exit 1\necho Don't\ngh pr ready 5 )",
   '& {\n  $env:GH_TOKEN = (gh auth token -u shivinate7)\n  if (-not $env:GH_TOKEN) { throw \'no token\' }\n'
   '  echo "Don\'t"\n  try { gh pr ready 5 } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue }\n}')
glt("sudo gh after the token is allowed", "allow", "shivinate7", "sudo gh pr ready 5")
glt("env GH_HOST=x gh after the token is allowed", "allow", "shivinate7", "env GH_HOST=x gh pr ready 5")
gl("sudo gh with no token login is denied", "deny", "sudo gh pr ready 5", "sudo gh pr ready 5")
gl("env GH_HOST=x gh with no token login is denied", "deny", "env GH_HOST=x gh pr ready 5", "env GH_HOST=x gh pr ready 5")
gl("a PowerShell Set-Location with a trailing backslash, then gh with no token login, is denied", "deny",
   'cd "/repo/"\ngh pr view 5', r'Set-Location "C:\repo\"' + "\ngh pr view 5")
gl("a PowerShell Set-Location with a trailing backslash, then the token, then gh, is allowed", "allow",
   'cd "/repo/"\n' + bash_block("shivinate7", "gh pr view 5"),
   'Set-Location "C:\\repo\\"\n' + ps_block("shivinate7", "gh pr view 5"))
gl("a PowerShell cd to a backslash path, then the token, then gh, is allowed", "allow",
   "cd /Users/me/repo\n" + bash_block("shivinate7", "gh pr view 5"),
   "cd C:\\Users\\me\\repo\n" + ps_block("shivinate7", "gh pr view 5"))
glt("ssemwal-cdc on a repo not under shivinate7 is allowed", "allow", "ssemwal-cdc",
    "gh api repos/ssemwal-cdc/ops-tools/pulls/5")
gl("mac on shivinate7 and PowerShell on ssemwal-cdc, each on its own repo, are allowed", "allow",
   bash_block("shivinate7", "gh api repos/shivinate7/x"),
   ps_block("ssemwal-cdc", "gh api repos/ssemwal-cdc/ops-tools/pulls/5"))
gl("a gh command in a # comment line is allowed", "allow", "# gh pr ready 5", "# gh pr ready 5")
gl("a gh command echoed as text is allowed", "allow", 'echo "gh pr list"', 'echo "gh pr list"')
gl("a command that is only gh auth login is allowed", "allow", "gh auth login", "gh auth login")
gl("a command with no gh is allowed", "allow", "python3 hooks/test_guard.py", "python3 hooks/test_guard.py")
gl("ghq is not gh and is allowed", "allow", "ghq get x", "ghq get x")

# The old switch no longer chooses a login: a block that only switches is refused, and so is one that switches then runs gh.
gl("a bare switch to shivinate7 is refused", "deny", GL_SWITCH, GL_SWITCH)
gl("a switch to shivinate7, then gh api, is refused", "deny", GL_SWITCH + " && " + GL_PATCH, GL_SWITCH + "; " + GL_PATCH)
gl("the long form, a switch to shivinate7, then gh, is refused", "deny",
   "gh auth switch --user shivinate7 && gh pr ready 5", "gh auth switch --user shivinate7; gh pr ready 5")

# A printed token is refused. Each block here runs only gh auth calls, which the old reader never judged.
gl("a bare gh auth token is refused: it prints the token", "deny", "gh auth token -u shivinate7", "gh auth token -u shivinate7")
gl("a token printed by echo or Write-Output is refused", "deny",
   "echo $(gh auth token -u shivinate7)", "Write-Output (gh auth token -u shivinate7)")
gl("GH_TOKEN echoed is refused", "deny", "echo $GH_TOKEN", "Write-Output $env:GH_TOKEN")
gl("GH_TOKEN piped is refused", "deny", 'echo "$GH_TOKEN" | pbcopy', "$env:GH_TOKEN | Set-Clipboard")
gl("GH_TOKEN echoed inside a token block is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh auth status; echo $GH_TOKEN )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh auth status\nWrite-Output $env:GH_TOKEN\nRemove-Item Env:GH_TOKEN")

# A PowerShell block that sets the token must unset it. The mac half is a subshell, which needs no unset.
gl("a PowerShell token set with no Remove-Item is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh auth status )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh auth status")

# Refusals the old reader also makes, for the missing switch. Each has an allow above that the same reader denies.
gl("a gh command before the token is set is refused", "deny",
   "( gh pr ready 5; export GH_TOKEN=$(gh auth token -u shivinate7) )",
   "gh pr ready 5\n$env:GH_TOKEN = (gh auth token -u shivinate7)\nRemove-Item Env:GH_TOKEN")
glt("a token from a login outside the pair is refused", "deny", "someoneelse", "gh pr ready 5")
gl("a token from a literal value is refused", "deny",
   "( export GH_TOKEN=ghp_literal; gh pr ready 5 )",
   '$env:GH_TOKEN = "ghp_literal"\ngh pr ready 5\nRemove-Item Env:GH_TOKEN')
gl("a token from another source is refused", "deny",
   "( export GH_TOKEN=$(cat tok); gh pr ready 5 )",
   "$env:GH_TOKEN = (Get-Content tok)\ngh pr ready 5\nRemove-Item Env:GH_TOKEN")
glt("ssemwal-cdc from a token on a shivinate7 repo is refused", "deny", "ssemwal-cdc", "gh api repos/shivinate7/x")
glt("ssemwal-cdc from a token on the swlshiv/ settings repo is refused", "deny", "ssemwal-cdc", GL_PATCH)
gl("a PowerShell token with a gh command and no Remove-Item is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr ready 5 )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh pr ready 5")
gl("a token printed in a block that runs gh is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); echo $GH_TOKEN; gh pr ready 5 )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\nWrite-Output $env:GH_TOKEN\ngh pr ready 5\nRemove-Item Env:GH_TOKEN")

# Each shell judges its own text. A token in one shell does not stand for the other.
gl("a token in mac only is refused: PowerShell has none", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); " + GL_PATCH + " )", GL_PATCH)
gl("a token in PowerShell only is refused: mac has none", "deny",
   GL_PATCH, "$env:GH_TOKEN = (gh auth token -u shivinate7)\n" + GL_PATCH + "\nRemove-Item Env:GH_TOKEN")
gl("ssemwal-cdc on a swlshiv/ settings repo in PowerShell only is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); " + GL_PATCH + " )",
   "$env:GH_TOKEN = (gh auth token -u ssemwal-cdc)\n" + GL_PATCH + "\nRemove-Item Env:GH_TOKEN")

# A printed token is refused beside a token set, whatever the flags. gh auth status alone stays allowed.
gl("gh auth status -t beside a token set is refused: it prints the token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh auth status -t )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh auth status -t\nRemove-Item Env:GH_TOKEN")
gl("gh auth status --show-token beside a token set is refused: it prints the token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh auth status --show-token )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh auth status --show-token\nRemove-Item Env:GH_TOKEN")
gl("gh auth token with another login beside a token set is refused: it prints a token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh auth token -u ssemwal-cdc )",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh auth token -u ssemwal-cdc\nRemove-Item Env:GH_TOKEN")
gl("gh auth status alone is allowed", "allow", "gh auth status", "gh auth status")

# A gh command after the token block has closed runs as the machine login, so it is refused.
gl("gh after a closed token subshell is refused: it runs as the machine login", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr view 3 ); gh pr merge 3", "Write-Output done")
gl("a token subshell with a non-gh command after it is allowed", "allow",
   bash_block("shivinate7", "gh pr view 3") + "; echo done",
   ps_block("shivinate7", "gh pr view 3") + "\nWrite-Output done")

# Only the subshell form exports the token in bash. A plain line that exports it is refused.
gl("a bare export of the token on a plain line, then gh, is refused: only the subshell form is accepted", "deny",
   "export GH_TOKEN=$(gh auth token -u shivinate7)\ngh pr view 3",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh pr view 3\nRemove-Item Env:GH_TOKEN")

# Each block is judged by its own shell's form: a bash subshell is not a PowerShell set, and the reverse.
gl("a bash subshell inside a PowerShell block is refused", "deny", "echo done",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr view 3 )")
gl("a PowerShell token set inside a mac block is refused", "deny",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh pr view 3", "Write-Output done")

# A segment the reader cannot parse fails closed. Printing the environment beside a token set is refused.
gl("an unparsable segment beside a token set is refused: it fails closed", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr view 3 "unbalanced ); gh auth switch -u ssemwal-cdc',
   "Write-Output done")
gl("set -x beside a token set is refused: the trace can print the token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); set -x; gh pr view 3 )", "Write-Output done")
gl("printenv beside a token set is refused: it prints the token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); printenv; gh pr view 3 )", "Write-Output done")
gl("env piped to grep for token beside a token set is refused: it prints the token", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); env | grep -i token; gh pr view 3 )", "Write-Output done")

# A token segment closes itself, so the login resets: a gh command after it runs as the machine login.
gl("a token subshell that closes itself, then gh, is refused: the login resets", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7) )\ngh pr merge 3", "Write-Output done")
gl("a token subshell with gh inside, then a non-gh command, is allowed", "allow",
   bash_block("shivinate7", "gh pr view 3") + "\necho done",
   ps_block("shivinate7", "gh pr view 3") + "\nWrite-Output done")
gl("a token block split over lines, then gh after its close, is refused: the login resets", "deny",
   "(\nexport GH_TOKEN=$(gh auth token -u shivinate7)\ngh pr view 3\n)\ngh pr merge 3", "Write-Output done")
gl("a token block split over lines, then a non-gh command after its close, is allowed", "allow",
   "(\nexport GH_TOKEN=$(gh auth token -u shivinate7)\n[ -n \"$GH_TOKEN\" ] || exit 1\ngh pr view 3\n)\necho done",
   ps_block("shivinate7", "gh pr view 3") + "\nWrite-Output done")
gl("a token subshell with no space before its close, then gh, is refused: the login resets", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr view 3); gh pr merge 3", "Write-Output done")
gl("a token subshell with no space before its close, then a non-gh command, is allowed", "allow",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); [ -n \"$GH_TOKEN\" ] || exit 1; gh pr view 3); echo done",
   ps_block("shivinate7", "gh pr view 3") + "\nWrite-Output done")
# set and a bare export list the environment, which holds the token, so each is refused beside a token set.
gl("set beside a token set is refused: it lists the environment", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); set; gh pr view 3 )", "Write-Output done")
gl("a bare export beside a token set is refused: it lists the environment", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); export; gh pr view 3 )", "Write-Output done")

# The accepted forms: the check comes before the first gh command, and the PowerShell block is one wrapped statement.
# The one-line forms are allowed by the glt cases above; this one holds the wrapper with its pieces on separate lines.
gl("the PowerShell wrapper with its pieces on separate lines, and its clear in finally, is allowed", "allow",
   "echo done",
   "& {\n  $env:GH_TOKEN = (gh auth token -u shivinate7)\n  if (-not $env:GH_TOKEN) { throw 'no token' }\n"
   "  try {\n    gh pr ready 5\n    gh pr list\n  } finally {\n    Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue\n  }\n}")

# The token check. An empty token makes gh fall back to the machine login, so a block with no check before its first gh
# command is refused, and a check that cannot stop, or that comes after gh, does not count.
gl("a token block with no emptiness check before gh is refused", "deny",
   "( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr ready 5 )", "Write-Output done")
gl("a token check placed after the first gh command is refused", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); gh pr ready 5; [ -n "$GH_TOKEN" ] || exit 1; gh pr list )',
   "Write-Output done")
gl("a token check that cannot stop, with || true, is refused", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); [ -n "$GH_TOKEN" ] || true; gh pr ready 5 )', "Write-Output done")
gl("a token check that cannot stop, with || echo, is refused", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); [ -n "$GH_TOKEN" ] || echo x; gh pr ready 5 )', "Write-Output done")
# The PowerShell block is one wrapped statement: a pasted throw line stops nothing, and PowerShell never takes exit.
gl("a PowerShell old line form, with no wrap and no throw check, is refused", "deny", "echo done",
   "$env:GH_TOKEN = (gh auth token -u shivinate7)\ngh pr ready 5\nRemove-Item Env:GH_TOKEN")
gl("a PowerShell wrapper with no throw check is refused", "deny", "echo done",
   "& { $env:GH_TOKEN = (gh auth token -u shivinate7); try { gh pr ready 5 } "
   "finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }")
gl("a PowerShell wrapper with no Remove-Item in finally is refused", "deny", "echo done",
   "& { $env:GH_TOKEN = (gh auth token -u shivinate7); if (-not $env:GH_TOKEN) { throw 'no token' }; "
   "try { gh pr ready 5 } finally { Write-Output done } }")
gl("exit in a PowerShell wrapper is refused: it must throw", "deny", "echo done",
   "& { $env:GH_TOKEN = (gh auth token -u shivinate7); if (-not $env:GH_TOKEN) { exit 1 }; "
   "try { gh pr ready 5 } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }")
gl("a gh command after the PowerShell wrapper's closing brace is refused", "deny", "echo done",
   ps_block("shivinate7", "gh pr ready 5") + "; gh pr list")
gl("a bash block whose check names $env:GH_TOKEN, then gh, is refused: bash does not test the token", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); [ -n "$env:GH_TOKEN" ] || exit 1; gh pr ready 5 )',
   "Write-Output done")

# A check that stops only its own inner subshell does not stop the outer one: gh runs after the inner exit with the
# token empty. The plain form stays allowed (see the bash_block cases above).
gl("nested subshell check: a check in its own inner subshell, then gh, is refused: exit leaves only the inner one", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7)\n( [ -n "$GH_TOKEN" ] || exit 1 )\ngh pr list )', "Write-Output done")
gl("nested subshell check: a check in an inner subshell on one line, then gh, is refused", "deny",
   '( export GH_TOKEN=$(gh auth token -u shivinate7); ( [ -n "$GH_TOKEN" ] || exit 1 ); gh pr list )', "Write-Output done")

# The PowerShell scanner counts a brace only outside quotes, a comment and a here-string.
gl("PowerShell brace scan: a wrapper with a brace inside a quoted argument is allowed", "allow", "echo done",
   "& { $env:GH_TOKEN = (gh auth token -u shivinate7); if (-not $env:GH_TOKEN) { throw 'no token' }; "
   "try { gh pr view 3 --jq '{a}' } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }")
gl("PowerShell brace scan: a wrapper with a # } comment line is allowed", "allow", "echo done",
   "& {\n  $env:GH_TOKEN = (gh auth token -u shivinate7)\n  if (-not $env:GH_TOKEN) { throw 'no token' }\n"
   "  # }\n  try { gh pr view 3 } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue }\n}")
gl("PowerShell brace scan: a wrapper with a here-string holding a brace is allowed", "allow", "echo done",
   "& {\n  $env:GH_TOKEN = (gh auth token -u shivinate7)\n  if (-not $env:GH_TOKEN) { throw 'no token' }\n"
   "  try { gh pr view 3 --body @'\n}\n'@\n  } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue }\n}")
gl("PowerShell brace scan: a gh after a quoted brace that hides the wrapper's real close is refused", "deny", "echo done",
   "& { $env:GH_TOKEN = (gh auth token -u shivinate7); if (-not $env:GH_TOKEN) { throw 'no token' }; "
   "try { gh pr view 3 --jq '}' } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }; gh pr merge 3")

# A decision is not judged: it carries the command, with the form lines and gain and lose, and no token.
wp_write("gh login switch: a decision that holds a gh command with no token is not judged", "allow", "gh-login-switch",
         {"id": GL_DOC, "n": 928, "kind": "decision", "status": "open", "added": FIXTURE_ADDED, "title": "Protect main on claude-settings?",
          "recommended": "b", "why": "Waiting costs nothing; the login decides who runs it.",
          "context": OJ_FORM + "\n" + QD_LINE + "\n" + OJ_WAIT + "\nThe branch rule needs admin, and the active login decides who can run it.",
          "command": {"powershell": GL_PATCH, "mac": GL_PATCH},
          "options": [{"key": "a", "label": "Apply the rule", "how": "Run the command the item holds.",
                       "gain": "g", "lose": "l"},
                      {"key": "b", "label": "Keep it", "how": "Do nothing yet.", "gain": "g", "lose": "l"}]},
         doc_id=GL_DOC)

# A str_replace on the task's `command` is judged on the text that replaces old_str.
wp_write("gh login switch: a str_replace that adds a gh command with no token to command is denied", "deny",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="step one", new_str="step one\ngh pr merge 5")
wp_write("gh login switch: a str_replace on command that adds a token, then gh, is allowed", "allow",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="step one", new_str=bash_block("shivinate7", "gh pr merge 5"))
wp_write("gh login switch: a str_replace on command that adds the PowerShell wrapper with the token, then gh, is allowed",
         "allow", "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="step one", new_str=ps_block("shivinate7", "gh pr view 3"))
# A token subshell that closes itself does not cover the gh line after it, whichever path writes the text.
wp_write("gh login switch: a str_replace that adds a token subshell that closes itself, then gh, is denied", "deny",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="step one", new_str="( export GH_TOKEN=$(gh auth token -u shivinate7) )\ngh pr merge 3")
wp_write("gh login switch: a str_replace on command with no gh text is allowed", "allow",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="step one", new_str="step two")
# A gh line changed to another gh line adds no gh line, and holds no token in old or new, so nothing is removed.
wp_write("gh login switch: a str_replace that changes one gh line to another, with no token in either, is allowed",
         "allow", "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="gh pr view 3", new_str="gh pr view 4")
# An edit that removes the token from a command that still runs gh is refused.
wp_write("gh login switch: a str_replace that removes the token and leaves a gh line is denied", "deny",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str=bash_block("shivinate7", "gh pr view 3"), new_str="gh pr view 3")
wp_write("gh login switch: a str_replace that adds a gh line beside a gh line, with no token, is denied", "deny",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="gh pr view 3", new_str="gh pr view 3\ngh pr merge 3")
wp_write("gh login switch: a str_replace that adds a -R shivinate7/ repo to a gh line is denied", "deny",
         "gh-login-switch", None, action="str_replace", doc_id=GL_DOC, field="command",
         old_str="gh pr view 3", new_str="gh pr view 3 -R shivinate7/repo")


# --------------------------------------------------------------------------- a task names the check that showed only the owner can do it
