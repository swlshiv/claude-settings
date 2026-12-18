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


def hook_written_line():
    """The one line that hooks/session_gh_login.py writes into an empty env file, run with a stand-in gh on PATH.

    The hook makes no gh call, so the stand-in is never run, and the line holds no token. The line is read from the
    tree under test, so the controls built from it are never a copy of the hook's text.
    """
    folder = os.path.join(RUNNER_RUN, "gh-login-hook")
    bin_dir = os.path.join(folder, "bin")
    os.makedirs(bin_dir, exist_ok=True)
    gh_path = os.path.join(bin_dir, "gh")
    with open(gh_path, "w") as handle:
        handle.write("#!/bin/sh\nexit 0\n")
    os.chmod(gh_path, 0o755)
    with open(os.path.join(bin_dir, "gh.cmd"), "w") as handle:
        handle.write("@exit /b 0\r\n")
    env_file = os.path.join(folder, "env.txt")
    with open(env_file, "w"):
        pass
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in ("GH_TOKEN", "GITHUB_TOKEN", "CLAUDE_GH_LOGIN")}
    path_key = next((key for key in env if key.upper() == "PATH"), "PATH")
    env[path_key] = bin_dir + os.pathsep + env.get(path_key, "")
    env["CLAUDE_ENV_FILE"] = env_file
    subprocess.run([sys.executable, os.path.join(HERE, "session_gh_login.py")], input="{}", text=True, env=env,
                   timeout=60, check=True)
    with open(env_file, encoding="utf-8") as handle:
        rows = handle.read().splitlines()
    if len(rows) != 1:
        raise RuntimeError("the session login hook wrote %d lines, not one" % len(rows))
    return rows[0]


HOOK_LINE = hook_written_line()
gh_print_allow("the line the session login hook writes", HOOK_LINE)
gh_print_refuse("echo of the variable after the hook's line", HOOK_LINE + "\necho $GH_TOKEN")
