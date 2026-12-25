#!/usr/bin/env python3
"""Writes the generated index of the current checkout to an orphan branch, and writes no other branch.

Run in a clone of the repo (origin is the repo) whose HEAD is the commit to describe: the pages workflow checks out the tip
of the base branch, so a re-run of an old run builds the newest generated index, never an older one. The generator that GENERATOR names
(default: lint/hook_catalog.py of the checkout) runs twice, each time writing under a folder outside the tree with `--built-from`. The first run writes the records page and the
catalog, with `--link-base`: each link of the records page then points at the base branch. A checkout with no settings.json gets the records page and no catalog. The second, `--concepts`, writes each concept page filled from the
ruled store (the branch `roadmap`, fetched first at depth 1). Each page names the commit it was built from. One commit holds exactly those
pages, so a page that the generator no longer writes is gone from the branch in the same commit. Its parent is the branch's tip, and the first commit has none.
The commit message carries the line `Pages-source: <sha>`.

A run commits only when the pages differ from the tip's. The pages name their commit, so every new commit of the base branch
gives a new page, and only a re-run of the same commit changes nothing. The push is never forced. A push that origin rejects
is a red run: one workflow group runs one writer at a time, so a rejection means something else moved the branch, and the next
run builds on the new tip. A read that cannot run is UNKNOWN (exit 2), never a pass. So are a missing LINK_BASE, a generator that exits 2, and a generator that
writes no page while the pages branch stands: an empty output is more likely a fault than a fact. The same holds for a generator that writes no concept page while the branch holds one.

The token goes to the calls to origin alone (`ls-remote`, the fetches, the push), since a private repo refuses a read with none; the generator and every other child run without GH_TOKEN. Each fetch takes the tip only
(`--depth 1`): the run reads the pages tip's tree and parents the new commit on it, and reads the ruled store from the roadmap tip. A network call that stays under LOW_SPEED_LIMIT bytes a second for HANG_SECONDS_DEFAULT seconds ends by git's own silence stop
(`http.lowSpeedLimit` and `http.lowSpeedTime`: the hang rule of decision hang-stop, with the numbers of their one home, hooks/_nowindow.py). No wall-clock cap bounds a call: the job's own limit bounds the run.

Environment:
  LINK_BASE     the URL a link is made absolute against: the base branch's file view, such as https://host/owner/repo/blob/main/ (required; missing is UNKNOWN)
  PAGES_BRANCH  the branch to write (default pages); never the base branch
  BASE_BRANCH   the branch the links point to (default main)
  GENERATOR     the generator to run (default lint/hook_catalog.py of the checkout)
  GH_TOKEN      a token that can push; none is needed for a local origin. Given to the calls to origin alone

Output lines start `pages: pushed`, `pages: nothing changed`, `pages: nothing to publish`, `pages: refused:`, `pages: failed:` or `pages: UNKNOWN:`.
Exit 0: pushed, nothing changed, or nothing to publish with no pages branch. Exit 1: refused, or failed (the generator exited 1, or the push failed). Exit 2: UNKNOWN.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from base64 import b64encode

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lint"))
from _nowindow import HANG_SECONDS_DEFAULT, LOW_SPEED_LIMIT  # noqa: E402  the hang stop's one home: the seconds and the limit of git's silence stop
from hook_catalog import CONCEPTS_DIR  # noqa: E402  the folder of the concept pages: one home
from ruled_store import fetch_store_tip  # noqa: E402  names the ruled store's branch: one home

IDENTITY = {
    "GIT_AUTHOR_NAME": "github-actions[bot]",
    "GIT_AUTHOR_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
    "GIT_COMMITTER_NAME": "github-actions[bot]",
    "GIT_COMMITTER_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
}


class Stop(Exception):
    """A run that ends here, with its exit code and the line to print."""

    def __init__(self, code, line):
        super().__init__(line)
        self.code = code
        self.line = line


def unknown(why):
    return Stop(2, "pages: UNKNOWN: " + why)


def refused(why):
    return Stop(1, "pages: refused: " + why)


def failed(why):
    return Stop(1, "pages: failed: " + why)


SILENCE_STOP = ["-c", "http.lowSpeedLimit=%d" % LOW_SPEED_LIMIT, "-c", "http.lowSpeedTime=%d" % HANG_SECONDS_DEFAULT]  # a call to origin that stays under the limit that long ends: the hang rule, never a wall-clock cap


def without_token(env):
    return {k: v for k, v in env.items() if k != "GH_TOKEN"}


class Repo:
    def __init__(self, root, token):
        self.root = root
        self.auth = []
        if token:
            basic = b64encode(("x-access-token:" + token).encode()).decode()
            self.auth = ["-c", "http.extraheader=AUTHORIZATION: basic " + basic]
        self.env = without_token(dict(os.environ, GIT_TERMINAL_PROMPT="0", **IDENTITY))

    def git(self, *args, env=None, cwd=None, net=False, push=False):
        """net: a read of origin. push: the write. Each call to origin carries the token and ends on silence; no local call does either."""
        cmd = ["git"] + (SILENCE_STOP + self.auth if net or push else []) + list(args)
        return subprocess.run(cmd, cwd=cwd or self.root, env=env or self.env, capture_output=True, text=True, check=False)

    def out(self, *args, why):
        done = self.git(*args)
        if done.returncode != 0:
            raise unknown(why + ": " + done.stderr.strip())
        return done.stdout.strip()


def generate(root, generator, out, cfg, sha):
    """Run the generator for the records page and the catalog, then for the concept pages, both into `out`."""
    # The catalog is read from settings.json, so a repo with none gets the records page alone.
    records_only = [] if os.path.isfile(os.path.join(root, "settings.json")) else ["--records-only"]
    for mode in (["--link-base", cfg["link_base"], *records_only], ["--concepts"]):
        run = subprocess.run([sys.executable, generator, "--root", root, "--out", out, "--built-from", sha, *mode],
                             capture_output=True, text=True, check=False, env=without_token(os.environ))
        sys.stdout.write(run.stdout)
        if run.returncode != 0:
            why = "the generator failed (exit %d): %s" % (run.returncode, (run.stderr or run.stdout).strip())
            raise unknown(why) if run.returncode == 2 else failed(why)


def tree_of(repo, out, scratch):
    """The tree id of everything under `out`, written with a throwaway index, so that no ignore rule of the repo applies."""
    env = dict(repo.env, GIT_INDEX_FILE=os.path.join(scratch, "index"), GIT_WORK_TREE=out, GIT_DIR=repo.out("rev-parse", "--absolute-git-dir", why="no git dir"))
    for step in (("add", "-A", "-f", "--", "."), ("write-tree",)):
        done = repo.git(*step, env=env, cwd=out)
        if done.returncode != 0:
            raise unknown("%s failed: %s" % (step[0], done.stderr.strip()))
    return done.stdout.strip()


def stands(repo, branch):
    """True when origin holds the branch. A read that cannot run is UNKNOWN."""
    listed = repo.git("ls-remote", "--heads", "origin", "refs/heads/" + branch, net=True)
    if listed.returncode != 0:
        raise unknown("cannot read origin's %s: %s" % (branch, listed.stderr.strip()))
    return bool(listed.stdout.strip())


def fetch_tip(repo, branch):
    """Fetch the tip of origin's `branch` (depth 1) and return its commit, or None when origin has no such branch."""
    if not stands(repo, branch):
        return None
    fetched = repo.git("fetch", "--no-tags", "--depth", "1", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (branch, branch), net=True)
    if fetched.returncode != 0:
        raise unknown("fetch of %s failed: %s" % (branch, fetched.stderr.strip()))
    return repo.out("rev-parse", "refs/remotes/origin/" + branch, why="cannot read the fetched " + branch)


def fetch_store(repo):
    """Fetch the ruled store's branch, which the concept pages are filled from. A repo with no such branch needs none."""
    fetch_store_tip(repo.root, lambda branch: fetch_tip(repo, branch))


def holds_concept_pages(repo, tip):
    """True when the commit `tip` holds a concept page."""
    return bool(repo.out("ls-tree", "-r", "--name-only", tip, "--", CONCEPTS_DIR, why="cannot read the tip's tree"))


def publish(repo, branch, sha, tree, parent):
    if parent:
        if repo.out("rev-parse", parent + "^{tree}", why="cannot read the tip's tree") == tree:
            print("pages: nothing changed (%s already holds the pages of %s)" % (branch, sha))
            return 0
    message = "Write the generated pages for %s\n\nPages-source: %s\n" % (sha[:12], sha)
    commit = repo.out("commit-tree", tree, "-m", message, *(["-p", parent] if parent else []), why="commit-tree failed")
    pushed = repo.git("push", "origin", "%s:refs/heads/%s" % (commit, branch), push=True)
    if pushed.returncode != 0:
        raise failed("the push of %s to %s failed: %s" % (commit, branch, pushed.stderr.strip()))
    print("pages: pushed %s to %s (built from %s)" % (commit, branch, sha))
    return 0


def run(cfg):
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    if top.returncode != 0:
        raise unknown("this is not a git checkout")
    root = top.stdout.strip()
    repo = Repo(root, os.environ.get("GH_TOKEN"))
    branch = cfg["pages"]
    if branch == cfg["base"] or not re.fullmatch(r"[A-Za-z0-9._-]+", branch):
        raise refused("%s is not a branch this script may write: it must be a plain name, and not the base branch" % branch)
    sha = repo.out("rev-parse", "HEAD", why="no HEAD")
    scratch = tempfile.mkdtemp(prefix="pages-")
    try:
        out = os.path.join(scratch, "pages")
        os.makedirs(out)
        fetch_store(repo)
        generate(root, cfg["generator"] or os.path.join(root, "lint", "hook_catalog.py"), out, cfg, sha)
        parent = fetch_tip(repo, branch)
        if not any(files for _folder, _dirs, files in os.walk(out)):
            # A generator that writes no page is more likely a fault than a fact. With the branch standing, the old pages would stay as if current.
            if parent:
                raise unknown("the generator wrote no page, and %s still holds the pages of an older commit" % branch)
            print("pages: nothing to publish (the generator wrote no page, and %s has none)" % branch)
            return 0
        if parent and holds_concept_pages(repo, parent) and not os.path.isdir(os.path.join(out, *CONCEPTS_DIR.split("/"))):
            # The same fault, for the concept pages alone: the generator wrote the other pages, so the branch would drop its concept pages as if none were left.
            raise unknown("the generator wrote no concept page, and %s still holds the concept pages of an older commit" % branch)
        return publish(repo, branch, sha, tree_of(repo, out, scratch), parent)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main():
    link_base = os.environ.get("LINK_BASE", "")
    try:
        if not link_base:
            raise unknown("LINK_BASE is not set, so no link can be made absolute")
        return run({
            "link_base": link_base,
            "pages": os.environ.get("PAGES_BRANCH", "pages"),
            "base": os.environ.get("BASE_BRANCH", "main"),
            "generator": os.environ.get("GENERATOR", ""),
        })
    except Stop as stop:
        print(stop.line, file=sys.stderr if stop.code else sys.stdout)
        return stop.code


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
