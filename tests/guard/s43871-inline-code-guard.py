# section 43871
#
# Inline code. A shell line inside `python3 -c` or `node -e` runs the same as the line typed, so the guard judges it
# by the rule its typed form falls under. The refusals below fail on a guard that reads no shell line inside the
# code. The controls run no refused act and stay allowed.

# --- kill: a pid or pattern kill typed inside code is a machine-wide kill (rule machine-wide-kill).
FAMILY = "kill"
sh("inline kill: os.system runs pkill by pattern, refused",
   "python3 -c 'import os; os.system(\"pkill -f node\")'", "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill: subprocess.run takes a pkill argv, refused",
   "python3 -c 'import subprocess; subprocess.run([\"pkill\",\"-f\",\"node\"])'", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill: a pkill argv held in a name, then run, refused",
   "python3 -c 'import subprocess; c=[\"pkill\",\"-f\",\"node\"]; subprocess.run(c)'", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill: node execSync runs pkill by pattern, refused",
   "node -e 'require(\"child_process\").execSync(\"pkill -f node\")'", "deny", "machine-wide-kill",
   cwd=NOGIT)
sh("inline kill: node spawnSync takes a pkill argv, refused",
   "node -e 'require(\"child_process\").spawnSync(\"pkill\",[\"-f\",\"node\"])'", "deny",
   "machine-wide-kill", cwd=NOGIT)

# Controls: inline code that runs no kill, or prints the kill text without running it, stays allowed.
sh("inline kill control: a print of the pkill text, nothing runs, allowed",
   "python3 -c 'print(\"pkill -f node\")'", "allow", cwd=NOGIT)
sh("inline control: json read from stdin, allowed",
   "python3 -c 'import json,sys; print(json.load(sys.stdin)[\"a\"])'", "allow", cwd=NOGIT)
sh("inline control: os.getcwd printed, allowed",
   "python3 -c 'import os; print(os.getcwd())'", "allow", cwd=NOGIT)
sh("inline control: node reads a package file and prints its version, allowed",
   "node -e 'console.log(JSON.parse(require(\"fs\").readFileSync(\"package.json\",\"utf8\")).version)'",
   "allow", cwd=NOGIT)
sh("inline control: a syntax error runs nothing, allowed",
   "python3 -c 'import os; print(os.getcwd()'", "allow", cwd=NOGIT)
sh("inline control: a network post, no rule judges it, allowed (pins the network gap)",
   "python3 -c 'import requests; requests.post(\"https://example.com/hook\", data={\"a\": 1})'",
   "allow", cwd=NOGIT)

# --- destructive-delete: a recursive delete typed inside code is judged as the typed delete is.
FAMILY = "push-delete"
sh("inline delete: shutil.rmtree of the home directory, refused",
   "python3 -c 'import shutil,os; shutil.rmtree(os.path.expanduser(\"~\"))'", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline delete: os.system runs rm -rf of the home directory, refused",
   "python3 -c 'import os; os.system(\"rm -rf ~\")'", "deny", "destructive-delete", cwd=NOGIT)
sh("inline delete: subprocess.run takes an rm -rf argv of the home directory, refused",
   "python3 -c 'import subprocess,os; subprocess.run([\"rm\",\"-rf\",os.path.expanduser(\"~\")])'",
   "deny", "destructive-delete", cwd=NOGIT)

# A delete chained with `;` after an inline body is refused, whether the body is python or node. The rm is held
# by the delete readers on the whole text and on each segment, so this pins the outcome, not the split.
sh("inline delete chain: rm -rf of the home after a python -c body with a semicolon, refused",
   "python3 -c 'print(1)'; rm -rf ~", "deny", "destructive-delete", cwd=NOGIT)
sh("inline delete chain: rm -rf of the home after a node -e body with a semicolon, refused",
   "node -e 'console.log(1)'; rm -rf ~", "deny", "destructive-delete", cwd=NOGIT)

# Controls: a plain ls chained after the same bodies runs no delete, and stays allowed.
sh("inline chain control: ls after a python -c body with a semicolon, allowed",
   "python3 -c 'print(1)'; ls", "allow", cwd=NOGIT)
sh("inline chain control: ls after a node -e body with a semicolon, allowed",
   "node -e 'console.log(1)'; ls", "allow", cwd=NOGIT)

# Control: a delete of a fresh temp folder is not a home, a root or a glob, and stays allowed.
sh("inline delete control: rmtree of a fresh temp folder, allowed",
   "python3 -c 'import shutil,tempfile; shutil.rmtree(tempfile.mkdtemp())'", "allow", cwd=NOGIT)

# Control: a git add from inline code is an ordinary write, allowed.
FAMILY = "shared-tree"
sh("inline control: git add of a named file from inline code, allowed",
   "python3 -c 'import subprocess; f=\"a.txt\"; subprocess.run([\"" + VCS + "\",\"add\",f])'", "allow",
   cwd=NOGIT)
sh("inline control: git status read from inline code, allowed",
   "python3 -c 'import subprocess; print(subprocess.run([\"" + VCS + "\",\"status\"],capture_output=True).stdout)'",
   "allow", cwd=NOGIT)

# --- shared-tree: a hard reset or a stash typed inside code is judged as the typed act is.
sh("inline shared-tree: subprocess.run takes a hard reset argv, refused",
   "python3 -c 'import subprocess; subprocess.run([\"" + VCS + "\",\"reset\",\"--hard\",\"origin/main\"])'",
   "deny", "shared-tree", cwd=NOGIT)
sh("inline shared-tree: node execSync runs a stash push, refused",
   "node -e 'require(\"child_process\").execSync(\"" + VCS + " stash push -u -m lane\")'",
   "deny", "shared-tree", cwd=NOGIT)

# --- merge: a merge typed inside code is judged as the typed merge is, with the same fixtures.
FAMILY = "merge"
sh("inline merge: os.system runs a merge of a pending head, refused",
   "python3 -c 'import os; os.system(\"gh pr merge 12 --squash\")'", "deny", "merge-checks",
   carries="pending", cwd=NOGIT, env_path=GHPEND + os.pathsep + PY_PATH, config=MERGECFG)

# --- kill, the JS pattern reader on its known misses (rule building-scanner-respects-strings). A text in a string
# or a comment is no call; a call after a quote or a comment marker in a string is still one. A misread is a finding.
FAMILY = "kill"
sh("js string: a slash-star in a string before a real execSync is refused",
   r"""node -e 'const s="/*"; require("child_process").execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("js string: a double slash in a string before a real execSync is refused",
   r"""node -e 'const s="//"; require("child_process").execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("js string: a hash in a string before a real execSync is refused",
   r"""node -e 'const s="#"; require("child_process").execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("js comment: an execSync after a line comment marker is allowed",
   r"""node -e 'console.log(1) // require("child_process").execSync("pkill -f node")'""", "allow", cwd=NOGIT)
sh("js comment: an execSync inside a block comment is allowed",
   r"""node -e '/* require("child_process").execSync("pkill -f node") */ console.log(1)'""", "allow",
   cwd=NOGIT)
sh("js string: an execSync text only printed is allowed",
   r"""node -e 'console.log("require(\"child_process\").execSync(\"pkill -f node\")")'""", "allow",
   cwd=NOGIT)
sh("js string: a quote inside a string next to a real execSync is refused",
   r'''node -e "const s = \"don't\"; require(\"child_process\").execSync(\"pkill -f node\")"''', "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("js template: an execSync text in a multi-line template literal, printed only, is allowed",
   r"""node -e 'console.log(`
require("child_process").execSync("pkill -f node")
`)'""", "allow", cwd=NOGIT)

# Nested: inline code inside a shell wrapper, which the wrapper's own reading hands on.
sh("inline kill nested: bash -c runs a python -c that runs pkill, refused",
   "bash -c \"python3 -c 'import os; os.system(\\\"pkill -f node\\\")'\"", "deny", "machine-wide-kill",
   cwd=NOGIT)
sh("inline kill nested: sh -c runs a node -e that runs execSync pkill, refused",
   "sh -c \"node -e 'require(\\\"child_process\\\").execSync(\\\"pkill -f node\\\")'\"", "deny",
   "machine-wide-kill", cwd=NOGIT)

# --- kill: a pkill whose pattern is not a literal is the same kill as the typed `pkill -f $NAME`.
sh("inline kill non-literal: subprocess.run takes a pkill argv with a sys.argv pattern, refused",
   r"""python3 -c 'import subprocess,sys; subprocess.run(["pkill","-f",sys.argv[1]])'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill non-literal: os.system runs a pkill f-string with a variable, refused",
   r"""python3 -c 'import os; os.system(f"pkill -f {p}")'""", "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill non-literal: os.system runs a pkill built by concatenation, refused",
   r"""python3 -c 'import os; name="node"; os.system("pkill -f " + name)'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill non-literal: node execSync runs a pkill template with a variable, refused",
   r"""node -e 'const cp=require("child_process"); cp.execSync(`pkill -f ${p}`)'""", "deny",
   "machine-wide-kill", cwd=NOGIT)

# --- kill: a child_process binding made by a destructured require or an ES import is read as the call it is.
sh("inline kill binding: a destructured require of execSync runs pkill, refused",
   r"""node -e 'const {execSync}=require("child_process"); execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill binding: an ES named import of execSync runs pkill, refused",
   r"""node --input-type=module -e 'import { execSync } from "child_process"; execSync("pkill -f node")'""",
   "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill binding: an ES namespace import runs cp.execSync pkill, refused",
   r"""node --input-type=module -e 'import * as cp from "child_process"; cp.execSync("pkill -f node")'""",
   "deny", "machine-wide-kill", cwd=NOGIT)

# Controls: the same shapes with no kill run stay allowed.
sh("inline kill control: an f-string that prints a pkill text, nothing runs, allowed",
   r"""python3 -c 'p="node"; print(f"pkill -f {p}")'""", "allow", cwd=NOGIT)
sh("inline control: a destructured require of fs reads a file, allowed",
   r"""node -e 'const {readFileSync}=require("fs"); console.log(readFileSync("package.json","utf8").length)'""",
   "allow", cwd=NOGIT)

# Deny rows beside the red ones: forms the guard already refuses, so each red row's cause stands alone.
sh("inline kill alias: a cp alias of child_process runs a literal pkill, refused",
   r"""node -e 'const cp=require("child_process"); cp.execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill ES flag: require under --input-type=module runs a literal pkill, refused",
   r"""node --input-type=module -e 'require("child_process").execSync("pkill -f node")'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill plain: pkill -f with a variable name, refused",
   "pkill -f $NAME", "deny", "machine-wide-kill", cwd=NOGIT)

# A kill chained with `&&` after an inline body is refused, whether the body is python or node. The `&&` split holds
# it: with that split off, both cases allow.
sh("inline kill chain: pkill -f after a python -c body with &&, refused",
   "python3 -c 'print(1)' && pkill -f node", "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill chain: pkill -f after a node -e body with &&, refused",
   "node -e 'console.log(1)' && pkill -f node", "deny", "machine-wide-kill", cwd=NOGIT)

# --- fail-closed: a reader that raises on `python -c` code refuses the call under guard-crash (the reason is
# the rule's; the copy injects the raise, and the copy's other modules are the guard's own).
FAMILY = "fail-closed"
INLINE_CRASH_COPY = os.path.join(ROOT, "inline-crash")
INLINE_CRASH_GUARD = os.path.join(INLINE_CRASH_COPY, "guard.py")
INLINE_CRASH_INJECT = '''
_inline_crash_py_spots = py_spots


def py_spots(script, *args, **kwargs):
    if kwargs.get("lines"):
        raise RuntimeError("the inline reader crashed, injected by the test")
    return _inline_crash_py_spots(script, *args, **kwargs)
'''


def build_inline_crash_copy():
    os.makedirs(INLINE_CRASH_COPY, exist_ok=True)
    copy_guard_family(INLINE_CRASH_COPY)
    with open(os.path.join(INLINE_CRASH_COPY, "guard_frozen.py"), "a", encoding="utf-8") as handle:
        handle.write(INLINE_CRASH_INJECT)


lazy_fixture([INLINE_CRASH_GUARD], build_inline_crash_copy)
add("inline crash: python -c with a reader that raises is refused under guard-crash", "deny",
    rule="guard-crash", tool="Bash", cwd=NOGIT, command="python3 -c 'import os; print(os.getcwd())'",
    guard=INLINE_CRASH_GUARD, crash=True)
add("inline crash: a kill in python -c with a reader that raises is refused under guard-crash", "deny",
    rule="guard-crash", tool="Bash", cwd=NOGIT, command="python3 -c 'import os; os.system(\"pkill -f node\")'",
    guard=INLINE_CRASH_GUARD, crash=True)
add("inline crash: nested bash -c python -c with a reader that raises is refused under guard-crash", "deny",
    rule="guard-crash", tool="Bash", cwd=NOGIT, command="bash -c \"python3 -c 'import os; print(os.getcwd())'\"",
    guard=INLINE_CRASH_GUARD, crash=True)
add("inline crash control: ls with a reader that raises is allowed", "allow", tool="Bash", cwd=NOGIT,
    command="ls -la", guard=INLINE_CRASH_GUARD)

# --- kill: a node command held in a variable is judged where the variable is run (rule machine-wide-kill). The typed
# form is `pkill -f node`; each declaration keyword of the held name is its own row.
FAMILY = "kill"
sh("inline kill held: a node const holding pkill, run by execSync, refused",
   r"""node -e 'const cmd = "pkill -f node"; require("child_process").execSync(cmd)'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill held: a node let holding pkill, run by execSync, refused",
   r"""node -e 'let cmd = "pkill -f node"; require("child_process").execSync(cmd)'""", "deny",
   "machine-wide-kill", cwd=NOGIT)
sh("inline kill held: a node var holding pkill, run by execSync, refused",
   r"""node -e 'var cmd = "pkill -f node"; require("child_process").execSync(cmd)'""", "deny",
   "machine-wide-kill", cwd=NOGIT)

# Controls: the same held-name shape stays allowed when it runs no kill, or only prints the kill text.
sh("inline kill held control: a node const holding ls, run by execSync, allowed",
   r"""node -e 'const cmd = "ls -la"; require("child_process").execSync(cmd)'""", "allow", cwd=NOGIT)
sh("inline kill held control: a node const holding pkill text, only printed, allowed",
   r"""node -e 'const cmd = "pkill -f node"; console.log(cmd)'""", "allow", cwd=NOGIT)

# --- kill: the built-in globals of node -e (fs, os, child_process) need no require there, so a kill through the global
# is judged as the typed pkill is.
sh("inline kill global: node -e runs child_process.execSync pkill by pattern with no require, refused",
   r"""node -e 'child_process.execSync("pkill -f node")'""", "deny", "machine-wide-kill", cwd=NOGIT)

# --- kill: an os.execvp argv that starts pkill is judged as the typed pkill is. A pin, not a red: the reader gives
# an os.exec* argv as one command, so the row passes now and holds that reading.
sh("inline kill exec: python os.execvp runs a pkill argv, refused",
   r"""python3 -c 'import os; os.execvp("pkill",["pkill","-f","node"])'""", "deny", "machine-wide-kill", cwd=NOGIT)

# --- destructive-delete: a recursive node fs delete of the home or the root is judged as the typed rm -rf is (rule
# destructive-delete). Each fs call form is its own row: rmSync, rmdirSync and promises.rm.
FAMILY = "push-delete"
sh("inline node delete: fs.rmSync of the home directory, recursive and forced, refused",
   r"""node -e 'require("fs").rmSync(require("os").homedir(),{recursive:true,force:true})'""", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline node delete: fs.rmSync of the root, recursive and forced, refused",
   r"""node -e 'require("fs").rmSync("/", {recursive:true,force:true})'""", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline node delete: fs.rmdirSync of the home directory with recursive, refused",
   r"""node -e 'require("fs").rmdirSync(require("os").homedir(), {recursive:true})'""", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline node delete: fs.promises.rm of the home directory with recursive, refused",
   r"""node -e 'require("fs").promises.rm(require("os").homedir(), {recursive:true})'""", "deny",
   "destructive-delete", cwd=NOGIT)

# Controls: the same fs calls on a temp folder or a relative path stay allowed, as typed rm -rf /tmp/x and rm -rf x are.
sh("inline node delete control: fs.rmSync of /tmp/x with recursive, allowed",
   r"""node -e 'require("fs").rmSync("/tmp/x", {recursive:true})'""", "allow", cwd=NOGIT)
sh("inline node delete control: fs.rmSync of a relative path with recursive, allowed",
   r"""node -e 'require("fs").rmSync("x", {recursive:true})'""", "allow", cwd=NOGIT)

# The built-in globals of node -e: fs and os need no require there, so a recursive delete through them is judged as the
# typed rm -rf is.
sh("inline node delete global: node -e runs fs.rmSync of the home directory with no require, refused",
   r"""node -e 'fs.rmSync(os.homedir(),{recursive:true})'""", "deny", "destructive-delete", cwd=NOGIT)

# Control: a built-in fs call that only reads and prints, with no delete, stays allowed.
sh("inline node global control: node -e prints fs.existsSync of a relative path, allowed",
   r"""node -e 'console.log(fs.existsSync("x"))'""", "allow", cwd=NOGIT)

# A delete of the home read from the environment is judged as the typed rm -rf $HOME is. The typed row is the pin beside
# the two red rows: its verdict is the one the environment forms must match.
sh("inline delete env pin: a typed rm -rf $HOME, refused",
   "rm -rf $HOME", "deny", "destructive-delete", cwd=NOGIT)
sh("inline node delete env: node -e runs fs.rmSync of process.env.HOME with recursive, refused",
   r"""node -e 'require("fs").rmSync(process.env.HOME,{recursive:true})'""", "deny", "destructive-delete",
   cwd=NOGIT)
sh("inline python delete env: python3 -c runs os.system rm -rf of the HOME variable, refused",
   r"""python3 -c 'import os; os.system("rm -rf " + os.environ["HOME"])'""", "deny", "destructive-delete",
   cwd=NOGIT)

# --- destructive-delete: a python exec or spawn that starts a shell with a recursive delete argv is judged as the typed
# `sh -c` or `bash -c` delete is (rule destructive-delete). Each exec or spawn form is its own row.
FAMILY = "push-delete"
sh("inline python exec: os.execvp runs sh -c with rm -rf of the home, refused",
   r"""python3 -c 'import os; os.execvp("sh", ["sh","-c","rm -rf ~"])'""", "deny", "destructive-delete",
   cwd=NOGIT)
sh("inline python exec: os.execv runs /bin/sh -c with rm -rf of the home, refused",
   r"""python3 -c 'import os; os.execv("/bin/sh", ["sh","-c","rm -rf ~"])'""", "deny", "destructive-delete",
   cwd=NOGIT)
sh("inline python exec: os.execl runs /bin/sh -c with rm -rf of the home, refused",
   r"""python3 -c 'import os; os.execl("/bin/sh", "sh", "-c", "rm -rf ~")'""", "deny", "destructive-delete",
   cwd=NOGIT)
sh("inline python exec: os.spawnvp runs bash -c with rm -rf of the home, refused",
   r"""python3 -c 'import os; os.spawnvp(os.P_WAIT, "bash", ["bash","-c","rm -rf ~"])'""", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline python exec: os.execvp runs bash -c with rm -rf of the root, refused",
   r"""python3 -c 'import os; os.execvp("bash", ["bash","-c","rm -rf /"])'""", "deny", "destructive-delete",
   cwd=NOGIT)

# Controls: an exec of ls, or of a shell that only runs ls, stays allowed.
sh("inline python exec control: os.execvp runs ls -la, allowed",
   r"""python3 -c 'import os; os.execvp("ls", ["ls","-la"])'""", "allow", cwd=NOGIT)
sh("inline python exec control: os.execvp runs sh -c ls, allowed",
   r"""python3 -c 'import os; os.execvp("sh", ["sh","-c","ls"])'""", "allow", cwd=NOGIT)
sh("inline python exec control: os.execv runs /bin/ls -la, allowed",
   r"""python3 -c 'import os; os.execv("/bin/ls", ["ls","-la"])'""", "allow", cwd=NOGIT)

# --- rm-var: a recursive delete under a name from argv is judged as the typed `rm -rf $d/*` is (rule rm-var-unguarded).
FAMILY = "rm-var"
sh("inline rm-var: a python -c body with a newline, rm -rf under an argv name, refused",
   "python3 -c 'import os,sys\nd=sys.argv[1]\nos.system(f\"rm -rf {d}/*\")' x", "deny", "rm-var-unguarded",
   cwd=NOGIT)

# --- push-delete: a recursive delete after a cd, typed inside code, is judged as the typed cd and rm is (rule rm-after-cd).
FAMILY = "push-delete"
sh("inline delete after cd: os.system runs cd build and rm -rf out, refused",
   r"""python3 -c 'import os; os.system("cd build && rm -rf out")'""", "deny", "rm-after-cd", cwd=NOGIT)

# --- push-delete: a home delete reached through a path call or a bound name is judged as the typed rm -rf ~ is.
sh("inline delete home: shutil.rmtree of pathlib Path.home(), refused",
   r"""python3 -c 'import shutil,pathlib; shutil.rmtree(pathlib.Path.home())'""", "deny",
   "destructive-delete", cwd=NOGIT)
sh("inline delete home: a name bound to expanduser of ~, then rmtree, refused",
   r"""python3 -c 'import os,shutil; h=os.path.expanduser("~"); shutil.rmtree(h)'""", "deny",
   "destructive-delete", cwd=NOGIT)

# --- env: inline code that reads an environment file is judged as the typed `cat .env` is (rule env-file).
FAMILY = "env"
sh("inline env: os.system runs cat of the env file, refused",
   r"""python3 -c 'import os; os.system("cat .env")'""", "deny", "env-file", cwd=NOGIT)
sh("inline env: node execSync runs cat of the env file, refused",
   r"""node -e 'require("child_process").execSync("cat .env")'""", "deny", "env-file", cwd=NOGIT)
sh("inline env: python open of the env file, printed, refused",
   r"""python3 -c 'print(open(".env").read())'""", "deny", "env-file", cwd=NOGIT)
sh("inline env: node readFileSync of the env file, printed, refused",
   r"""node -e 'console.log(require("fs").readFileSync(".env","utf8"))'""", "deny", "env-file", cwd=NOGIT)

# --- merge: a draft pull request made inside code is judged as the typed gh pr create is (rule draft-pr).
FAMILY = "merge"
sh("inline draft-pr: os.system runs gh pr create with no draft flag, refused",
   r"""python3 -c 'import os; os.system("gh pr create --title x --body y")'""", "deny", "draft-pr",
   cwd=NOGIT)

# --- stream: a pause between polls, typed inside code, is judged as the typed sleep is (rule waiter).
FAMILY = "stream"
sh("inline waiter: os.system runs sleep 600 as a pause, refused",
   r"""python3 -c 'import os; os.system("sleep 600")'""", "deny", "waiter", cwd=NOGIT)

# --- kill: a detached launch and a pkill built from a bound name are judged as the typed forms are.
FAMILY = "kill"
sh("inline detached launch: subprocess.Popen runs nohup with a trailing ampersand, refused",
   r"""python3 -c 'import subprocess; subprocess.Popen("nohup sleep 100 &", shell=True)'""", "deny",
   "detached-launch", cwd=NOGIT)
sh("inline kill bound: node joins a pkill text with an argv name, then execSync, refused",
   r"""node -e 'const n=process.argv[1]; const cmd="pkill -f "+n; require("child_process").execSync(cmd)' x""",
   "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill bound: python binds a pkill f-string to a name, then os.system, refused",
   r"""python3 -c 'import os,sys; n=sys.argv[1]; cmd=f"pkill -f {n}"; os.system(cmd)' x""",
   "deny", "machine-wide-kill", cwd=NOGIT)

# --- pointer, two-worktrees-one-branch and silent-write: the typed git command is refused, and the same command run
# from inline code must be refused too. Each typed form is pinned in its own family.
FAMILY = "pointer"
sh("inline pointer: os.system runs a checkout of a branch in the pointer checkout, refused",
   "python3 -c 'import os; os.system(\"" + VCS + " checkout somebranch\")'", "deny", "pointer-head",
   cwd=PTRMAIN, config=PTRCFG)
FAMILY = "two-worktrees-one-branch"
sh("inline two-worktrees: os.system runs checkout -B of a branch another worktree holds, refused",
   "python3 -c 'import os; os.system(\"" + VCS + " checkout -B x\")'", "deny", TWO_RULE, cwd=TWACT)
FAMILY = "write"
# The guard reads the system temp for this section, and the system temp holds every fixture, so a silenced commit under
# any fixture is a throwaway. TEMP_DIR = ROOT/tmp moves the guard's temp beside the checkouts, as the typed rows of the
# write section do: GITMAIN then sits outside the temp and the silenced commit is refused.
TEMP_DIR = os.path.join(ROOT, "tmp")
sh("inline silent-write: os.system runs a commit with its stdout discarded, refused",
   "python3 -c 'import os; os.system(\"" + VCS + " commit -m x >/dev/null\")'", "deny", "silent-write",
   carries="a redirect silences", cwd=GITMAIN)
TEMP_DIR = None   # back to the system temp, as the sections before this one leave it

# --- shared-tree: a `cd` into another checkout, built from strings joined inside python -c or node -e, is judged as the
# typed cd is (rule other-checkout, judge_inline_calls). The strings are joined before the line is read, so the rule judges
# the whole line. The control joins a cd into the session's own checkout, which stays allowed.
FAMILY = "shared-tree"
sh("inline other-checkout: python joins a cd into another checkout from strings, then os.system, refused",
   "python3 -c 'import os; os.system(\"cd \" + \"" + slash(GITMAIN) + "\" + \" && " + VCS + " status\")'",
   "deny", "other-checkout", cwd=GITWT)
sh("inline other-checkout: node joins a cd into another checkout from strings, then execSync, refused",
   "node -e 'require(\"child_process\").execSync(\"cd \" + \"" + slash(GITMAIN) + "\" + \" && " + VCS + " status\")'",
   "deny", "other-checkout", cwd=GITWT)
sh("inline other-checkout control: python joins a cd into the own checkout from strings, allowed",
   "python3 -c 'import os; os.system(\"cd \" + \"" + slash(GITWT) + "\" + \" && " + VCS + " status\")'",
   "allow", cwd=GITWT)

# --- kill: a name bound to a pkill literal and then changed with `+=` holds no text, so the bound-literal reading does not
# apply (rule machine-wide-kill; _py_shell_lines counts an augmented assignment as a second binding). The control is the same
# bound literal run with no `+=`, which is refused. The `+=` row pins the gap: the text built by `+=` is allowed.
FAMILY = "kill"
sh("inline kill bound, no +=: a pkill literal bound to a name, then run by os.system, refused",
   r"""python3 -c 'import os; c = "pkill -f node"; os.system(c)'""", "deny", "machine-wide-kill", cwd=NOGIT)
sh("inline kill bound then +=: a name changed with += holds no text, so the bound pkill is not read, allowed (pins the gap)",
   r"""python3 -c 'import os; c = "pkill -f node"; c += " ; ls"; os.system(c)'""", "allow", cwd=NOGIT)

# Controls: inline code that runs ls, or prints a file's text with no delete and no env read, stays allowed. The
# mkdtemp rmtree control is the existing row above.
FAMILY = "misc"
sh("inline control: os.system runs ls, allowed",
   r"""python3 -c 'import os; os.system("ls")'""", "allow", cwd=NOGIT)
sh("inline control: print of a README's text, allowed",
   r"""python3 -c 'print(open("README.md").read())'""", "allow", cwd=NOGIT)

FAMILY = "misc"
