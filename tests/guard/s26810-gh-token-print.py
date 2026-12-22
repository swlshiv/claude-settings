# section 26810
FAMILY = "gh-token-print"
#
# The session login hook writes GH_TOKEN into every Bash call's environment. A command that prints that
# token, or lists the whole environment, puts the token in the transcript. Refuse cases name the rule; allow
# cases are the forms the rule must leave alone.
GH_TOKEN_RULE = "gh-token-print"


def gh_print_refuse(name, command, tool="Bash"):
    sh("gh-token-print: refuse " + name, command, "deny", GH_TOKEN_RULE, tool=tool, cwd=NOGIT)


def gh_print_allow(name, command, tool="Bash"):
    sh("gh-token-print: allow " + name, command, "allow", tool=tool, cwd=NOGIT)


# Printing the token. Each print verb takes the variable, in its plain, braced or quoted form.
gh_print_refuse("echo of the variable", 'echo "$GH_TOKEN"')
gh_print_refuse("echo of the braced variable", 'echo "${GH_TOKEN}"')
gh_print_refuse("printf of the variable", 'printf "%s\\n" "$GH_TOKEN"')
gh_print_refuse("cat of a here-string holding the variable", 'cat <<< "$GH_TOKEN"')
gh_print_refuse("echo of the variable into a file", 'echo "$GH_TOKEN" > token.txt')

# Listing the environment. A bare env, printenv, set, export or declare prints every variable.
gh_print_refuse("printenv of the variable", "printenv GH_TOKEN")
gh_print_refuse("bare env", "env")
gh_print_refuse("bare env piped to grep", "env | grep TOKEN")
gh_print_refuse("bare printenv", "printenv")
gh_print_refuse("bare set", "set")
gh_print_refuse("bare export", "export")
gh_print_refuse("export -p", "export -p")
gh_print_refuse("declare -x", "declare -x")
gh_print_refuse("declare -p alone", "declare -p")
gh_print_refuse("declare -p of the variable", "declare -p GH_TOKEN")
# A null-separator flag, a full path, a wrapper or a joined stderr does not stop env from listing every variable.
gh_print_refuse("env with a null-separator flag", "env -0")
gh_print_refuse("printenv with a null-separator flag", "printenv -0")
gh_print_refuse("env by its full path", "/usr/bin/env")
gh_print_refuse("env run by command", "command env")
gh_print_refuse("env in a subshell", "(env)")
gh_print_refuse("env with stderr joined to its output, piped to head", "env 2>&1 | head")

# Reading the token itself. gh auth token prints it unless it is assigned to a variable.
gh_print_refuse("gh auth token on its own", "gh auth token -u shivinate7")
gh_print_refuse("gh auth token inside echo", "echo $(gh auth token -u shivinate7)")
gh_print_refuse("gh auth status with -t", "gh auth status -t")
gh_print_refuse("gh auth status with --show-token", "gh auth status --show-token")

# A trace prints each expanded command, so it prints the token when the token is in the line.
gh_print_refuse("set -x with the variable", 'set -x; : "$GH_TOKEN"')
gh_print_refuse("bash -x with the variable", 'bash -x ./probe.sh "$GH_TOKEN"')

# The PowerShell tool holds the same variable and lists the same environment.
gh_print_refuse("PowerShell Write-Output of the variable", "Write-Output $env:GH_TOKEN", tool="PowerShell")
gh_print_refuse("PowerShell Write-Host of the variable", "Write-Host $env:GH_TOKEN", tool="PowerShell")
gh_print_refuse("PowerShell Out-File of the variable", "$env:GH_TOKEN | Out-File token.txt", tool="PowerShell")
gh_print_refuse("PowerShell Get-ChildItem Env:", "Get-ChildItem Env:", tool="PowerShell")
gh_print_refuse("PowerShell dir env:", "dir env:", tool="PowerShell")
gh_print_refuse("PowerShell Write-Output of gh auth token",
              "Write-Output (gh auth token -u shivinate7)", tool="PowerShell")

# Forms that use the token without printing it. The variable is tested, never shown.
gh_print_allow("test that the variable is set", '[ -n "$GH_TOKEN" ]')
gh_print_allow("the variable as a set or unset word", "echo ${GH_TOKEN:+set}")
gh_print_allow("env -u drops the variable for one command", "env -u GH_TOKEN gh pr list --limit 1")
gh_print_allow("env with a variable for one command", "env VAR=x gh pr list --limit 1")
gh_print_allow("a login token for one command", "GH_TOKEN=$(gh auth token -u shivinate7) gh pr list --limit 1")
gh_print_allow("gh auth token assigned to a variable", "TOK=$(gh auth token -u shivinate7)")
gh_print_allow("gh auth status without -t", "gh auth status")
gh_print_allow("gh auth login", "gh auth login")
gh_print_allow("echo of text that only names the variable", 'echo "GH_TOKEN is set by the hook"')
gh_print_allow("a comment that only names the variable", "gh pr list --limit 1  # GH_TOKEN comes from the hook")
gh_print_allow("git log that names an env-like word", "git log --oneline -3 --grep=environment")
gh_print_allow("ls with no variable", "ls -la")
gh_print_allow("printenv of a variable other than the token", "printenv HOME")
gh_print_allow("set with an option and no variable", "set -e; gh pr list --limit 1")
gh_print_allow("set -x with no variable", "set -x; gh pr list --limit 1")
gh_print_allow("export of a named value", "export FOO=1")
gh_print_allow("PowerShell test that the variable is set", "if ($env:GH_TOKEN) { 'set' }", tool="PowerShell")
gh_print_allow("PowerShell assignment of gh auth token",
               '$env:GH_TOKEN = $(gh auth token -u shivinate7)', tool="PowerShell")

# The hand-off forms that set the token for one shell line, and the PowerShell form that drops it after use.
gh_print_allow("hand-off block that sets the token and tests it",
               '( export GH_TOKEN=$(gh auth token -u shivinate7); [ -n "$GH_TOKEN" ] || exit 1; gh pr list --limit 1 )')
gh_print_allow("PowerShell block that sets the token and drops it",
               "& { $env:GH_TOKEN = (gh auth token -u shivinate7); if (-not $env:GH_TOKEN) { throw 'no token' }; "
               "try { gh pr list } finally { Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue } }",
               tool="PowerShell")

# A quoted heredoc body is data that a command writes, so it shows nothing. A body the shell runs (an unquoted
# delimiter expands it, `bash` runs it) is read as shell, so it still refuses.
gh_print_allow("git commit message from a quoted heredoc that names the variable",
               'git commit -m "$(cat <<\'EOF\'\nThe hook sets $GH_TOKEN for each call.\nEOF\n)"')
gh_print_allow("file written from a quoted heredoc that names gh auth token", "cat > x.md <<'EOF'\ngh auth token\nEOF")
gh_print_allow("file written from a quoted heredoc whose body is env", "cat > x.md <<'EOF'\nenv\nEOF")
gh_print_allow("python reads a quoted heredoc that prints text naming the variable",
               "python - <<'EOF'\nprint('use $GH_TOKEN here')\nEOF")
gh_print_allow("file written from a quoted heredoc with a lone apostrophe, then an env line",
               "cat > x.md <<'EOF'\nDon't\nenv\nEOF")
gh_print_refuse("unquoted heredoc whose body expands the variable into cat", "cat <<EOF\nThe value is $GH_TOKEN\nEOF")
gh_print_refuse("quoted heredoc body that bash runs and echoes the variable", "bash <<'EOF'\necho $GH_TOKEN\nEOF")
gh_print_refuse("echo of the variable after a quoted heredoc", "cat <<'EOF'\nsome text\nEOF\necho $GH_TOKEN")
gh_print_refuse("echo of the variable after a heredoc body with a lone apostrophe",
                "cat > x.md <<'EOF'\nDon't\nEOF\necho $GH_TOKEN")
gh_print_refuse("echo of the variable after a comment with a lone apostrophe",
                "gh pr list --limit 1  # don't\necho $GH_TOKEN")

# A single-quoted literal is not expanded, so a print of it shows text. Its second line may name the variable.
gh_print_allow("echo of a two-line single-quoted literal that names the variable",
               "echo 'The hook sets\n$GH_TOKEN for each call'")
gh_print_refuse("echo of the variable in a string that holds a hash opener", 'echo "see #1" "$GH_TOKEN"')

# A pipe that counts or hashes the variable prints no token. A tee or a base64 still shows it.
gh_print_allow("echo of the variable piped to wc -c", 'echo -n "$GH_TOKEN" | wc -c')
gh_print_allow("printf of the variable piped to sha256sum", 'printf %s "$GH_TOKEN" | sha256sum')
gh_print_refuse("echo of the variable through tee into wc", 'echo "$GH_TOKEN" | tee /dev/stderr | wc -c')
gh_print_refuse("printf of the variable piped to base64", 'printf %s "$GH_TOKEN" | base64')

# declare -p of a named array, and declare -x with an assignment, name one variable and do not list the environment.
gh_print_allow("declare -p of a named array", "declare -p myarr")
gh_print_allow("declare -x with an assignment", "declare -x FOO=1")
gh_print_allow("env with a command and an option, not a listing", "/usr/bin/env python3 --version")
gh_print_allow("command env that drops the variable for one command", "command env -u GH_TOKEN gh pr list --limit 1")


FAKE_TOKEN = "gho_Fake0123456789abcdefghijklmnopqrstuv"  # what the stand-in gh prints


def hook_written_line():
    """The two plain lines that hooks/session_gh_login.py writes into an empty env file, run with a stand-in gh on PATH.

    The hook runs `gh auth token -u <login>` once, so the stand-in prints a fake token shaped like a real one; no real
    token is read. The text is read from the tree under test, so the controls built from it are never a copy of the
    hook's text.
    """
    folder = os.path.join(RUNNER_RUN, "gh-login-hook")
    bin_dir = os.path.join(folder, "bin")
    os.makedirs(bin_dir, exist_ok=True)
    gh_path = os.path.join(bin_dir, "gh")
    with open(gh_path, "w") as handle:
        handle.write("#!/bin/sh\necho %s\nexit 0\n" % FAKE_TOKEN)
    os.chmod(gh_path, 0o755)
    with open(os.path.join(bin_dir, "gh.cmd"), "w") as handle:
        handle.write("@echo %s\r\n@exit /b 0\r\n" % FAKE_TOKEN)
    env_file = os.path.join(folder, "env.txt")
    with open(env_file, "w"):
        pass
    # PYTHONPATH and LOADER_PROBE_LOG carry the compile probe of test_guard_beat.py: a hook child that kept them
    # would count as a guard start, and the loader count would see the hook's own compile.
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in ("GH_TOKEN", "GITHUB_TOKEN", "CLAUDE_GH_LOGIN", "PYTHONPATH", "LOADER_PROBE_LOG")}
    path_key = next((key for key in env if key.upper() == "PATH"), "PATH")
    env[path_key] = bin_dir + os.pathsep + env.get(path_key, "")
    env["CLAUDE_ENV_FILE"] = env_file
    subprocess.run([sys.executable, os.path.join(HERE, "session_gh_login.py")], input="{}", text=True, env=env,
                   timeout=60, check=True)
    with open(env_file, encoding="utf-8") as handle:
        rows = handle.read().splitlines()
    if len(rows) != 2:
        raise RuntimeError("the session login hook wrote %d lines, not the two plain lines" % len(rows))
    return "\n".join(rows)


HOOK_LINE = hook_written_line()
gh_print_allow("the lines the session login hook writes", HOOK_LINE)
gh_print_refuse("echo of the variable after the hook's line", HOOK_LINE + "\necho $GH_TOKEN")
