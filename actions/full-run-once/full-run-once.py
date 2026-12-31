#!/usr/bin/env python3
"""Has this work a green full run already? A run started by hand asks before its heavy jobs (decision full-run-once).

skip=true when the newest hand-started run of the calling workflow that ran a heavy job ran them all green on:
- the files of this commit (the same commit, or another with the same tree); or
- the first parent of this commit, where this commit only joins that parent with the default branch: its tree is
  `git merge-tree --write-tree <parent> <M>` for a commit M of the default branch.
The heavy jobs are those the merge queue runs in place of a pull request (rules.queue_proof_jobs, read from the calling
workflow). Anything else is skip=false: another event, AGAIN=true, the default branch or a commit already in it, no such
run, or a question that cannot be answered. It always exits 0.

Env: EVENT, HEAD_SHA, REF_NAME, DEFAULT_BRANCH, AGAIN, REPO, GH_TOKEN, GITHUB_WORKSPACE (a checkout with full history),
WORKFLOW. Cost on a run by hand: one read of the runs, one read of the jobs for each run whose tree matches, and for a
join one `git merge-tree` for each default-branch commit that the parent lacks. No file kept, no process left.
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a child start and its hang stop
SPEC = importlib.util.spec_from_file_location("push_skip", os.path.join(HERE, "..", "push-skip", "push-skip.py"))
PUSH_SKIP = importlib.util.module_from_spec(SPEC)  # the one home of the API read and of the proof jobs
SPEC.loader.exec_module(PUSH_SKIP)


def git(env, *args, ok=(0,)):
    done = _nowindow.run(["git", "-C", env["GITHUB_WORKSPACE"], *args], hang=_nowindow.hang_seconds_default(),
                         capture_output=True, text=True)
    if done.returncode not in ok:
        raise PUSH_SKIP.Unknown("git %s failed: %s" % (args[0], done.stderr.strip()))
    return done


def rev(env, name):
    return git(env, "rev-parse", "--verify", name).stdout.strip()


def run_verdict(env, run, read):
    """True when the run ran every heavy job green, False when one of them ran and did not pass, None when it proves neither."""
    body = read("actions/runs/%s/jobs" % run["id"], {"per_page": str(PUSH_SKIP.PAGE)}, env)
    jobs = body.get("jobs") if isinstance(body, dict) else None
    if not isinstance(jobs, list) or len(jobs) >= PUSH_SKIP.PAGE:
        raise PUSH_SKIP.Unknown("the jobs read of run %s is no whole list" % run["id"])
    results = []
    for name in PUSH_SKIP.proof_jobs(env):
        # A matrix job is named `<job> (<shard>)`. A step that skipped is no gap: it skips on a run by hand every time.
        rows = [j.get("conclusion") for j in jobs if j.get("name") == name or str(j.get("name")).startswith(name + " (")]
        results += rows or [None]
    if any(result not in ("success", "skipped", None) for result in results):
        return False
    return True if all(result == "success" for result in results) else None


def proof_of(env, tree, runs, read):
    """(verdict, run) of the newest run on `tree` that says either way, or (None, None)."""
    for run in runs:
        if run["head_commit"]["tree_id"] == tree:
            verdict = run_verdict(env, run, read)
            if verdict is not None:
                return verdict, run
    return None, None


def only_joins(env, commit, parent, branch):
    """True when the tree of `commit` is the clean merge of `parent` with a commit of `branch`, so it holds no change of its own."""
    tree = rev(env, commit + "^{tree}")
    for main in git(env, "rev-list", "--first-parent", branch, "^" + parent).stdout.split():
        merged = git(env, "merge-tree", "--write-tree", parent, main, ok=(0, 1))
        if merged.returncode == 0 and merged.stdout.split()[0] == tree:
            return True
    return False


def proven(env, read):
    """What proved the work of HEAD_SHA, as a sentence, or None."""
    commit = env["HEAD_SHA"]
    branch = "refs/remotes/origin/" + env["DEFAULT_BRANCH"]
    # A commit of the default branch merged with the commit before it gives its own tree, so it would read as a join.
    if git(env, "merge-base", "--is-ancestor", commit, branch, ok=(0, 1)).returncode == 0:
        return None
    body = read("actions/workflows/%s/runs" % os.path.basename(PUSH_SKIP.workflow_path(env)),
                {"event": "workflow_dispatch", "status": "completed", "per_page": str(PUSH_SKIP.PAGE)}, env)
    runs = body["workflow_runs"]
    verdict, run = proof_of(env, rev(env, commit + "^{tree}"), runs, read)
    if verdict is not None:
        return "A run by hand was green on the files of this commit: %s" % run["html_url"] if verdict else None
    parents = git(env, "rev-list", "--parents", "-n", "1", commit).stdout.split()[1:]
    if not parents:
        return None
    verdict, run = proof_of(env, rev(env, parents[0] + "^{tree}"), runs, read)
    if verdict and only_joins(env, commit, parents[0], branch):
        return "A run by hand was green on %s, and this commit only joins that one with %s: %s" % (
            parents[0][:9], env["DEFAULT_BRANCH"], run["html_url"])
    return None


def decide(env, read=PUSH_SKIP.get):
    """(skip, the line that says why)."""
    if env.get("EVENT") != "workflow_dispatch":
        return False, "This run was not started by hand, so it runs as its event asks."
    if env.get("AGAIN") == "true":
        return False, "This run asks for the whole suite again, so it runs in full."
    if not env.get("DEFAULT_BRANCH") or env.get("REF_NAME") == env.get("DEFAULT_BRANCH"):
        return False, "A run on the default branch runs in full."
    try:
        proof = proven(env, read)
    except Exception as error:  # any failure to answer is the same answer: run everything
        return False, "Whether this work has a green full run is not known, so the run goes on in full: %s" % error
    if not proof:
        return False, "No run by hand has proven this work, so the run goes on in full."
    return True, proof + "\nThe heavy jobs do not start. Start the run with `again: true` to run the whole suite anyway."


def main():
    skip, why = decide(os.environ)
    print(why, flush=True)
    for name, text in (("GITHUB_STEP_SUMMARY", why), ("GITHUB_OUTPUT", "skip=%s" % ("true" if skip else "false"))):
        if os.environ.get(name):
            with open(os.environ[name], "a", encoding="utf-8") as handle:
                handle.write(text + "\n")
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    raise SystemExit(main())
