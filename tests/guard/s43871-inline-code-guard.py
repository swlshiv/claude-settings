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

FAMILY = "misc"
