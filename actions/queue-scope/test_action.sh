#!/usr/bin/env bash
# The shared queue-scope action's fixture suite. queue-scope.sh runs against a stub gh, so nothing reaches the network. action.yml's
# wiring is read and its run line is run. ci-scope.sh runs the same script and holds no second copy of the read, and a lone copy of it
# (merge/merge.py --express, merge/combine_train.py) still works with no sibling. Each case prints ok or FAIL, and the exit is 0 only
# when every case is ok.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
unset REPO BASE_REF GH_REPO GH_TOKEN GH_STUB_RULES GH_STUB_EXIT
# One run folder per test run (test-temp-standard): lint/_test_temp.py makes it under the repo's one temp root.
work=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' "$root/lint") || work=""
[ -n "$work" ] || { echo "FAIL - run folder: lint/_test_temp.py made no run folder"; exit 1; }
mkdir -p "$work/bin" || { echo "FAIL - run folder: the folder could not be made"; exit 1; }  # the python step above may have removed it at its exit
trap 'rm -rf "$work"' EXIT
bad=0
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; bad=1; }

# The stub gh: logs its arguments, prints $GH_STUB_RULES and exits $GH_STUB_EXIT.
cat > "$work/bin/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_STUB_LOG"
printf '%s' "${GH_STUB_RULES:-}"
exit "${GH_STUB_EXIT:-0}"
STUB
chmod +x "$work/bin/gh"
export PATH="$work/bin:$PATH" GH_STUB_LOG="$work/gh.log"

queue='[{"type":"required_status_checks"},{"type":"merge_queue"}]'
# read_case <name> <want> <rules> <gh exit> <REPO> <BASE_REF> <wanted gh log>
read_case() {
  : > "$GH_STUB_LOG"; : > "$work/output"
  got=$(GH_STUB_RULES="$3" GH_STUB_EXIT="$4" REPO="$5" BASE_REF="$6" GITHUB_OUTPUT="$work/output" bash "$here/queue-scope.sh"); rc=$?
  calls=$(cat "$GH_STUB_LOG")
  [ "$got" = "$2" ] && ok "$1: prints $2" || no "$1: printed '$got', wanted $2"
  [ "$rc" -eq 0 ] && ok "$1: exits 0" || no "$1: exit $rc, wanted 0"
  [ "$calls" = "$7" ] && ok "$1: the gh calls are as wanted" || no "$1: gh was called with '$calls', wanted '$7'"
  [ ! -s "$work/output" ] && ok "$1: writes no GITHUB_OUTPUT" || no "$1: wrote GITHUB_OUTPUT, which the caller owns"
}
call='api repos/o/r/rules/branches/release?per_page=100'
read_case "a queue rule" true "$queue" 0 o/r release "$call"
read_case "no queue rule" false '[{"type":"required_status_checks"}]' 0 o/r release "$call"
read_case "gh fails after it prints a queue rule" false "$queue" 1 o/r release "$call"
read_case "invalid JSON" false '[{"type":"merge_queue"' 0 o/r release "$call"
read_case "an object, not a list" false '{"type":"merge_queue"}' 0 o/r release "$call"
read_case "an empty REPO" false "$queue" 0 "" release ""
read_case "an empty BASE_REF" false "$queue" 0 o/r "" ""

# action.yml: the wiring, then its run line with the action path filled in.
action="$here/action.yml"
has() { grep -qxF -- "$1" "$action" 2>/dev/null && ok "action.yml: $2" || no "action.yml: $2 is missing"; }
has '  using: composite' "the composite form"
has '    value: ${{ steps.read.outputs.queued }}' "the queued output read from the read step"
has '      id: read' "the step id read"
has '        GH_TOKEN: ${{ github.token }}' "GH_TOKEN from the job token"
has '        REPO: ${{ github.repository }}' "REPO from the repository"
has '        BASE_REF: ${{ github.base_ref }}' "BASE_REF from the base branch"
run_line=$(sed -n 's/^      run: //p' "$action")
run_line=${run_line//'${{ github.action_path }}'/$here}
for want in true false; do
  rules='[]'; [ "$want" = true ] && rules="$queue"
  : > "$work/output"
  GH_STUB_RULES="$rules" REPO=o/r BASE_REF=release GITHUB_OUTPUT="$work/output" bash -e -c "$run_line"
  got=$(cat "$work/output")
  [ "$got" = "queued=$want" ] && ok "action.yml: the run line writes queued=$want" || no "action.yml: the run line wrote '$got', wanted queued=$want"
done

# ci-scope.sh: it runs this script, and no code line of it reads the rules itself. Its comments may name the rule.
code=$(grep -v '^[[:space:]]*#' "$root/.github/scripts/ci-scope.sh")
case "$code" in *'actions/queue-scope/queue-scope.sh"'*) ok "ci-scope.sh runs queue-scope.sh" ;; *) no "ci-scope.sh does not run queue-scope.sh" ;; esac
case "$code" in *'rules/branches'*) no "ci-scope.sh holds a second copy of the rules read" ;; *) ok "ci-scope.sh holds no second rules read" ;; esac

# A lone copy of the real ci-scope.sh: a fixture repo whose main holds it and no queue-scope.sh. The merge tool's two readers run that
# copy, with REPO set and a gh that answers a queue rule, so the copy reaches its missing sibling. Only the ruling store reads of
# express_refusal are stubbed: its script run is real.
cat > "$work/lone.py" <<'PY'
import os, subprocess, sys, tempfile
root, work = sys.argv[1], sys.argv[2]
for folder in ("merge", "hooks", "lint"):
    sys.path.insert(0, os.path.join(root, folder))
import _test_git  # noqa: F401  test-run signing opt-out
import combine_train, layout, merge

tempfile.tempdir = work
repo = os.path.join(work, "lone")
os.makedirs(repo)

def git(*args):
    done = subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, "fixture: git %s failed: %s" % (" ".join(args), done.stderr)

def put(rel, data):
    path = os.path.join(repo, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)

git("init", "-q", "-b", "main")
for rel in (".github/scripts/ci-scope.sh", ".github/guard-inputs.txt", "hooks/guard-set.txt", "landed-dirs.txt"):
    with open(os.path.join(root, *rel.split("/")), "rb") as f:
        put(rel, f.read().replace(b"\r\n", b"\n"))
git("add", "-A")
git("commit", "-qm", "main")
git("checkout", "-q", "-b", "feat")
put("docs/notes/lone.md", b"- lone: a note\n")
git("add", "-A")
git("commit", "-qm", "prose")

bad = 0
def check(passed, name, got):
    global bad
    bad |= not passed
    print("ok   " + name if passed else "FAIL %s: got %r" % (name, got))

merge.fetch_branch = lambda *a, **k: "tip"
merge.ruled_store.has_ruling = lambda *a, **k: True
layout.record_branch = lambda *a, **k: "roadmap"
got = merge.express_refusal(repo, repo, "main", {"body": "Ruling: r1", "branch": "feat"})
check(got is None, "a lone copy: express_refusal passes a prose-only diff", got)
got = combine_train.scope_all_on(repo, "main", {1: ["docs/notes/lone.md"], 2: ["zz-no-arm-names-this"]})
check(got == {1: (False, ""), 2: (True, "")}, "a lone copy: scope_all_on reads both members", got)
sys.exit(bad)
PY
GH_STUB_RULES="$queue" REPO=o/r python3 -I "$work/lone.py" "$root" "$work" || no "a lone copy of ci-scope.sh: the merge tool's readers"

exit "$bad"
