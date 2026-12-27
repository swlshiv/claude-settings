#!/usr/bin/env python3
"""Fails when a change closes a debt without proof that its Retire step holds. Stdlib and git only.

    python3 lint/check_debt_retire.py [--upstream origin/main] [--head HEAD] [--strict]

A debt is closed when its file is deleted, or renamed out of the debts folder (lint/layout.py, kind debts). The
check reads that debt's Retire paragraph from the base and runs what it names, on the head:

  runnable  a backticked span that is a test file the head tracks (test_*.py, *_test.py, *.test.mjs, test_*.mjs,
            test_*.sh) runs as one argv, with no shell, from the head folder, under the hang stop. Non-zero is red, except exit 77.
            A missing interpreter, a start the OS refuses (OSError), a hang stop (no output byte and no CPU under the suite for the hang value),
            or exit 77 (the test says it could not run here) is unknown. A start that bin/verdict itself cannot make exits 127, which is red.
            Each run goes through bin/verdict, which holds the hang stop; no wall clock ends a suite.
            `<file>::<Name>` (a .py file only; Name = `Class` or `Class.test_method`) runs one case as `python3 <file> <Name>`:
            the run's output must hold unittest's `Ran N tests` line with N >= 1, else red ("ran no case"); a missing case is
            red; a run that only skipped is unknown. A file with no unittest.main( call is red at once ("cannot run one case").
            Name cases, so a Retire runs only what it needs.
            In one call a span that two closed debts name runs one time, and its result counts for each of them.
            A whole suite in SHARD_PROVEN_SUITES that env DEBT_RETIRE_SHARD_PROVEN names does not run: CI's shard jobs ran it on this tree.
  prose     a Retire that names no runnable check holds the close, unless the PR body cites a run:
            `Retire-run: <slug> -- <run URL>`, read as the Drops-lines line of check_silent_undo is. The run must be
            green and on the PR head or a commit above it. A cite also clears a check that could not run here (unknown);
            a red check is never cleared by a cite.

Exit 1 on any finding. CI runs this CLI on a merge queue run, and on a ready pull request with no queue (checks.yml; a queue run writes its own event file): it reads the PR body from the event file
(GITHUB_EVENT_PATH) and a cited run through `gh` (GH_TOKEN). With no event file the body is unread, so a close that
needs a cite reads unknown, never prose. Design: decision debt-close-runs-retire.
"""
import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import check_record_slugs as records  # noqa: E402  the one home of the record markers and the changed-files read
import check_silent_undo as undo  # noqa: E402  the one home of the PR body's key-line reading
import layout  # noqa: E402  the one home of where the debts folder is
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py; check_record_slugs puts hooks on the path)
from tree_export import link_dir, unlink_dir  # noqa: E402  the one home of a folder link into a temp copy (hooks/tree_export.py)
from git_bash import find_git_bash  # noqa: E402  the one home of the Git Bash lookup (hooks/git_bash.py): on Windows PATH's bash can be the WSL launcher

Unknown = records.Unknown  # a git read failed, so the closes are not known
CITE = "Retire-run"
CANNOT_RUN = 77  # a test exits 77 to say it could not run on this machine (the automake skip code): unknown, never red or pass
VERDICT = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "bin", "verdict")  # the one home of the hang stop; a copy of this module carries bin/ beside lint/ (checks.yml archives it)
TICK = 5  # seconds between two wakes of the wait in run_suite; it ends nothing, and the hang stop is the only limit on a suite
# Each runnable suffix with the argv that starts it. The check never runs anything else.
INTERPRETERS = {".py": ["python3"], ".mjs": ["node"], ".sh": ["bash"]}
TEST_NAME = re.compile(r"^(?:test_[^/]+\.(?:py|mjs|sh)|[^/]+_test\.py|[^/]+\.test\.mjs)$")
SPAN = re.compile(r"`([^`\s]+)`")  # no space inside: a lone backtick in prose never swallows the real span after it
CASE_NAME = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?$")  # a named span's Name: `Class` or `Class.test_method`, nothing else
CASE_SEP = "::"
CITE_LINE = re.compile(r"\s*(\S+)\s+--\s+(\S+)\s*$")
PROVEN_ENV = "DEBT_RETIRE_SHARD_PROVEN"  # checks.yml names in it, blank separated, each whole suite that its own shard jobs already ran on this tree
GUARD_SUITE = "hooks/test_guard.py"  # the suite the four guard shards run; .github/scripts/ci-scope.sh starts them for a close that names it
SHARD_PROVEN_SUITES = (GUARD_SUITE, "lint/test_compliance_probes.py")  # the whole suites a shard job can prove; any other path in PROVEN_ENV is nobody's proof
FAILING_LINE = re.compile(r"^(?:FAIL|ERROR)\b.*", re.M)  # a suite's own failing lines
CHILD_SECRETS = ("GH_TOKEN", "GITHUB_TOKEN")  # the CLI reads a cited run with them; a check child gets neither
RUN_URL_ID = re.compile(r"/actions/runs/(\d+)")


class Finding:
    def __init__(self, slug, kind, text):
        self.slug, self.kind, self.text = slug, kind, text

    def __repr__(self):
        return "Finding(%r, %r)" % (self.slug, self.kind)


def retire_text(lines):
    """The Retire paragraph of a debt: its marker line and the lines after it, up to a blank line or the next marker."""
    retire, any_marker = records.marker("Retire"), records.marker()
    out = []
    for line in lines:
        if out and (not line.strip() or any_marker.match(line)):
            break
        if out or retire.match(line):
            out.append(line)
    return " ".join(" ".join(out).split())


def split_span(span):
    """(file, case name or None) of a span: `path` or `path::Name`."""
    path, sep, name = span.partition(CASE_SEP)
    return path, (name if sep else None)


def spans(text, tracked):
    """The backticked test spans of `text` that the head tracks, in order, each once: a test file, or `<file>::<Name>` for one case of it."""
    found = []
    for s in SPAN.findall(text):
        s = s[2:] if s.startswith("./") else s
        path, name = split_span(s)
        if name is not None and (not CASE_NAME.match(name) or not path.endswith(".py")):  # only unittest reads a case name from argv
            continue
        if path in tracked and TEST_NAME.match(os.path.basename(path)) and os.path.splitext(path)[1] in INTERPRETERS and s not in found:
            found.append(s)
    return found


@contextlib.contextmanager
def scratch(wt, head):
    """A detached worktree of `head` under the temp dir, removed after: what a Retire test writes stays there and never reaches `wt`, except through a linked `node_modules`, which is the install itself (see link_packages).
    A tree that cannot be made yields None, and the test is unknown."""
    tmp = tempfile.mkdtemp(prefix="debt-retire-")
    tree = os.path.join(tmp, "tree")
    links = []
    try:
        made = _nowindow.run(["git", "-C", wt, "worktree", "add", "-q", "--detach", tree, head], capture_output=True).returncode == 0
        if made:
            links = link_packages(wt, tree)
        yield tree if made else None
    finally:
        # Each link goes first, as a link (link_dir's contract): a recursive delete that met one would empty the installed `node_modules`.
        # When a link stays, nothing is deleted, so the temp copy stays too.
        if all([unlink_dir(link) for link in links]):
            _nowindow.run(["git", "-C", wt, "worktree", "remove", "--force", tree], capture_output=True)
            shutil.rmtree(tmp, ignore_errors=True)


def link_packages(wt, tree):
    """Link the installed `node_modules` into the scratch tree, at the root and beside each package.json the tree holds.
    A fresh worktree has none, so a test that imports a package would exit "module not found" and read red (decision debt-close-runs-retire).
    Each folder comes from `wt` when `wt` has it, else from the main checkout of `wt`'s repository: the merge tool's `wt` is itself a
    fresh worktree, and the install lives in the checkout it was made from. No other place is read.
    The link is that install's own folder, so a Retire test that writes or deletes inside `node_modules` changes it (repaired by an install;
    decision debt-close-runs-retire). It reads the installed packages, never head's lockfile.
    A folder neither place has is not linked, so a test that needs it still fails. Best effort: a link that cannot be made leaves the test to run without it.
    Returns the links made, for scratch to remove with unlink_dir."""
    homes = [os.path.abspath(wt)]  # absolute: a relative link target would resolve inside the scratch tree, to itself
    main = installed_checkout(wt)
    if main and main not in homes:
        homes.append(main)
    made = []
    listed = _nowindow.run(["git", "-C", tree, "ls-files", "-z", "--", "package.json", "*/package.json"], capture_output=True, encoding="utf-8", errors="replace")
    for pkg in listed.stdout.split("\0"):
        rel = os.path.join(os.path.dirname(pkg), "node_modules")
        dst = os.path.join(tree, rel)
        src = next((s for s in (os.path.join(h, rel) for h in homes) if os.path.isdir(s)), None)
        if pkg and src and not os.path.lexists(dst):
            try:
                link_dir(src, dst)
                made.append(dst)
            except OSError:
                pass
    return made


def installed_checkout(wt):
    """The absolute path of the main checkout of `wt`'s repository: the folder that holds its `.git`, from git's common dir.
    None when git cannot say, or when the repository is bare (its common dir is not a `.git` folder), so no path is guessed."""
    got = _nowindow.run(["git", "-C", wt, "rev-parse", "--git-common-dir"], capture_output=True, encoding="utf-8", errors="replace")
    common = got.stdout.strip()
    if got.returncode or not common:
        return None
    common = os.path.abspath(os.path.join(wt, common))  # a relative answer is relative to `wt`
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def run_suite(cmd, cwd, tick, env):
    """subprocess.run's result for one suite, with its whole process tree ended when the checker is interrupted: a grandchild that holds the output
    pipes cannot outlive the check. The wait wakes every `tick` s and ends only when the suite does; the hang stop is bin/verdict's, in `cmd`.
    The suite leads a session of its own on POSIX, and SIGKILL to its group reaches every process it started, even when the suite itself ended;
    that kill also runs on a Python exception such as Ctrl-C, but a TERM or HUP to the checker ends it with no kill, and the suite runs on.
    Windows: `_nowindow.kill_tree` walks the tree with taskkill while the child lives."""
    kw = dict(cwd=cwd, env=env, encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if os.name != "nt":
        kw["start_new_session"] = True
    with _nowindow.Popen(cmd, **kw) as proc:
        try:
            while True:
                try:
                    out, err = proc.communicate(timeout=tick)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            if os.name == "nt":
                _nowindow.kill_tree(proc, signal.SIGTERM)
            else:
                with contextlib.suppress(OSError):
                    os.killpg(proc.pid, signal.SIGKILL)
            proc.kill()  # the leader too, when the group kill failed; Popen's exit then waits for it and closes the pipes
            raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def run_span(wt, span, hang=_nowindow.HANG_SECONDS_DEFAULT):
    """(kind, text) for one test: red on a non-zero exit, unknown when it could not run (exit 77, or a hang stop, too), else None.
    The suite runs under bin/verdict with VERDICT_HANG_SECONDS=`hang`: a suite with no output byte and no CPU under it for `hang` s is stopped.
    A named span (`<file>::<Name>`) runs as `python3 <file> <Name>`: unittest.main() picks the case from argv."""
    path, name = split_span(span)
    argv = list(INTERPRETERS[os.path.splitext(path)[1]])
    exe = (find_git_bash() if argv[0] == "bash" else shutil.which(argv[0]))
    if not exe:
        return "unknown", "%s is not on PATH, so %s did not run" % (argv[0], span)
    if name is not None and not runs_one_case(wt, path):
        return "red", "%s cannot run one case: the file has no unittest.main( call to read the name from argv" % span
    env = {k: v for k, v in os.environ.items() if k not in CHILD_SECRETS}  # the PR head's test code never reads the CLI's token
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"  # a Python suite's print() reaches the pipe at once, so the hang stop does not read a buffered suite as silent
    env["VERDICT_HANG_SECONDS"] = str(hang)
    fd, log = tempfile.mkstemp(prefix="debt-retire-", suffix=".log")  # verdict keeps the suite's whole output here, which is read after the run
    os.close(fd)
    env["VERDICT_LOG"] = log
    try:
        try:
            r = run_suite([sys.executable, VERDICT, exe, *argv[1:], path] + ([name] if name else []), cwd=wt, tick=TICK, env=env)
        except OSError as e:
            return "unknown", "%s did not start: %s" % (span, e)
        output = read_log(log)
    finally:
        with contextlib.suppress(OSError):
            os.remove(log)
    stop = _nowindow.stop_line(r.returncode, r.stdout.splitlines())
    if stop:  # the hang stop (or the disk stop) ended the suite and its tree: no verdict of its own
        return "unknown", "%s was stopped: %s" % (span, stop.split(" log=")[0])
    if r.returncode == CANNOT_RUN:
        return "unknown", "%s could not run here, exit %d" % (span, CANNOT_RUN)
    if r.returncode:
        failing = " | ".join(FAILING_LINE.findall(output))[:2000]
        said = failing or " | ".join(output.strip().splitlines()[-5:])[:400]
        return "red", "%s exited %d%s" % (span, r.returncode, ": " + said if said else "")
    if name is not None:
        ran, skipped = unittest_counts(output)
        if not ran:  # exit 0 proves nothing here: a file that never reaches unittest.main, or Python < 3.12 on a class with no tests, also exits 0
            return "red", "%s ran no case: the output has no unittest `Ran N tests` line with N >= 1" % span
        if skipped >= ran:
            return "unknown", "%s only skipped: no case ran" % span
    return None


def read_log(log):
    """The suite's output that bin/verdict kept in `log`, without verdict's own header line. "" when it cannot be read."""
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return ""
    return "\n".join(l for l in text.splitlines() if not l.startswith("=== verdict run "))


def runs_one_case(wt, path):
    """True when the test file's text holds `unittest.main(`: the early, clearer message. A comment or a string passes it; the `Ran N tests` line in run_span is the proof."""
    try:
        with open(os.path.join(wt, path), encoding="utf-8", errors="replace") as f:
            return "unittest.main(" in f.read()
    except OSError:
        return False


UNITTEST_RAN = re.compile(r"^Ran (\d+) tests? ", re.M)
UNITTEST_SKIPPED = re.compile(r"skipped=(\d+)")


def unittest_counts(output):
    """(cases run, cases skipped) from unittest's own summary: its last `Ran N tests` line, and the `skipped=N` after it. (0, 0) when there is no summary.
    The last match counts: a case that prints a summary of its own (a nested run) comes before the real one."""
    ran = list(UNITTEST_RAN.finditer(output))
    if not ran:
        return 0, 0
    skipped = UNITTEST_SKIPPED.findall(output[ran[-1].end():])
    return int(ran[-1].group(1)), int(skipped[-1]) if skipped else 0


def cites(pr_body):
    """{debt slug: run URL} from the `Retire-run: <slug> -- <url>` lines of the PR body's last paragraph. The last cite of a slug wins."""
    return cite_lines(undo.last_paragraph(pr_body))


def cite_lines(text):
    """{debt slug: run URL} from every `Retire-run:` line of `text`. Only cites() says which lines count."""
    res = {}
    for line in re.findall(r"^" + CITE + r":(.*)$", text, re.I | re.M | re.ASCII):
        m = CITE_LINE.match(line)
        if m:
            res[m.group(1)] = m.group(2)
    return res


def run_route(url):
    """The REST route, under repos/<owner>/<repo>/, of the workflow run a URL names. The one home of the cited-run read's route: the CLI and the merge tool both call it. Raises ValueError for a URL that names no run."""
    m = RUN_URL_ID.search(url)
    if not m:
        raise ValueError("%s is not a workflow run URL" % url)
    return "actions/runs/" + m.group(1)


def parse_run(out):
    """(conclusion, head sha) from the JSON a run read returned. conclusion is None while the run is going. Raises ValueError, KeyError or TypeError on any other reply."""
    d = json.loads(out)
    return d["conclusion"], d["head_sha"]


def gh_run_state(url):
    """(conclusion, head sha) of the run at `url`, read with `gh api` in the current repository. The CLI's run_state; the merge tool reads through its own gh retries and shares run_route and parse_run. Raises when the read fails."""
    r = _nowindow.run([_nowindow.resolve_program("gh"), "api", "repos/{owner}/{repo}/" + run_route(url)], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(" ".join((r.stdout + r.stderr).split())[:300] or "gh exited %d" % r.returncode)
    return parse_run(r.stdout)


def event_body(path):
    """The pull request body of the event file at `path` ("" for a null body), or None when it cannot be read: no path, no file, no JSON, or no pull_request in it."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)["pull_request"]["body"] or ""
    except (OSError, TypeError, ValueError, KeyError):
        return None


def judge_run(wt, head, url, run_state):
    """(kind, text) for a cited run, or None when it is green on the head or a commit above it."""
    if run_state is None:
        return "unknown", "no reader for the cited run %s" % url
    try:
        conclusion, sha = run_state(url)
    except Exception as e:  # any failed read: the run is unknown, never clear
        return "unknown", "the cited run %s could not be read: %s" % (url, " ".join(str(e).split()))
    if conclusion != "success":
        return "red", "the cited run %s ended %s, not success" % (url, conclusion)
    rc = _nowindow.run(["git", "-C", wt, "merge-base", "--is-ancestor", head, str(sha)], capture_output=True).returncode
    if rc == 0:
        return None
    if rc == 1:
        return "red", "the cited run %s is on %s, not on the PR head %s or a commit above it" % (url, str(sha)[:9], head[:9])
    return "unknown", "the cited run %s is on %s, which this checkout does not hold" % (url, str(sha)[:9])


SKIP = object()  # a rename inside the debts folder with its Retire unchanged: not a close


def closes(wt, base_ref, head):
    """(debt, closed, head sha, merge base, tracked files) for the debts `head` closes against `base_ref`, or None when it closes none. Raises Unknown."""
    try:
        debt = records.debt_file(wt)
    except layout.LayoutError as e:
        raise Unknown("the debts folder is not known: %s" % e)
    # A rename inside the folder is a close only when its Retire changed (decided in close_retire, once the texts are read).
    closed = [(old, new) for status, old, new in records.changes(wt, base_ref, head)[1]
              if debt(old) and (status == "D" or (status == "R" and (not debt(new) or new != old)))]
    if not closed:
        return None
    head = records.git_names(wt, "rev-parse", head + "^{commit}")[0].strip()
    mb = records.git_names(wt, "merge-base", base_ref, head)[0].strip()
    tracked = set(records.git_names(wt, "ls-tree", "-r", "-z", "--name-only", head))
    return debt, closed, head, mb, tracked


def close_retire(wt, base_ref, head, mb, debt, old, new):
    """The Retire text that judges the close of `old`, or SKIP when the rename is no close. Raises Unknown."""
    # The base tip's Retire is the one the base holds now. Only a base tip that lacks the file falls back to the fork point:
    # a failed read of a file it holds stays Unknown.
    held = records.git_names(wt, "ls-tree", "--full-tree", "-z", "--name-only", base_ref, "--", old)
    lines = records.show(wt, base_ref if held else mb, old)
    text = retire_text(lines)
    if new != old and debt(new) and text == retire_text(records.show(wt, head, new)):
        return SKIP
    return text


def closes_guard_suite(wt, base_ref, head="HEAD"):
    """True when a debt that `head` closes against `base_ref` names the whole guard suite in its Retire. Raises Unknown."""
    got = closes(wt, base_ref, head)
    if not got:
        return False
    debt, closed, head, mb, tracked = got
    for old, new in closed:
        text = close_retire(wt, base_ref, head, mb, debt, old, new)
        if text is not SKIP and GUARD_SUITE in spans(text, tracked):
            return True
    return False


def owed_cites(wt, base_ref, head, pr_body):
    """None when `head` closes no debt, else one refusal line for each closed debt whose Retire names no runnable check and whose cite
    `pr_body` lacks. It runs no test and reads no run: check() judges the cited run. Raises Unknown."""
    got = closes(wt, base_ref, head)
    if not got:
        return None
    debt, closed, head, mb, tracked = got
    counted, anywhere = cites(pr_body), cite_lines(pr_body)
    unfenced = cite_lines(undo.FENCE.sub("", pr_body))
    owed = []
    for old, new in closed:
        slug = os.path.basename(old)[:-3]
        text = close_retire(wt, base_ref, head, mb, debt, old, new)
        if text is SKIP or slug in counted or spans(text, tracked):
            continue
        line = "`%s: %s -- <run URL>`" % (CITE, slug)
        if slug in anywhere and slug not in unfenced:
            owed.append("debt %s: its `%s:` line stands in a code block, so it does not count. Write %s outside the code fence, in the body's last paragraph." % (slug, CITE, line))
        elif slug in anywhere:
            owed.append("debt %s: its `%s:` line stands outside the last paragraph of the PR body, so it does not count. Move %s to the body's last paragraph." % (slug, CITE, line))
        else:
            owed.append("debt %s closes with a Retire that names no runnable check, and the PR body cites no run for it. Add %s to the body's last paragraph." % (slug, line))
    return owed


def judge_close(wt, base_ref, head, mb, tracked, debt, old, new, cited, run_state, isolate, hang, ran):
    """The one judgment of a closed debt: a Finding, None when its Retire holds, or SKIP when the rename is no close.
    ran: {span: run_span's result}, shared by the closes of one call, so a span two debts name runs one time."""
    slug = os.path.basename(old)[:-3]
    text = close_retire(wt, base_ref, head, mb, debt, old, new)
    if text is SKIP:
        return SKIP
    todo = spans(text, tracked)
    if todo:
        proven = set(os.environ.get(PROVEN_ENV, "").split()) & set(SHARD_PROVEN_SUITES)  # only an exact whole-file span matches
        got = None
        for span in (s for s in todo if s not in proven):
            if span not in ran:
                with scratch(wt, head) if isolate else contextlib.nullcontext(wt) as tree:
                    ran[span] = run_span(tree, span, hang) if tree else ("unknown", "no scratch worktree for %s" % span)
            one = ran[span]
            if one and one[0] == "red":
                got = one
                break
            got = got or one  # an unknown sticks: only a red outranks it, whatever the order
        if got and got[0] == "unknown" and slug in cited:  # a check this machine cannot run: a green cited run proves it ran
            if (cite := judge_run(wt, head, cited[slug], run_state)) is None:
                return None
            got = cite
        if got:
            return Finding(slug, got[0], "debt %s: its Retire check %s. Retire: %s" % (slug, got[1], text))
        return None
    got = judge_run(wt, head, cited[slug], run_state) if slug in cited else ("prose", None)
    if got is None:
        return None
    if got[0] == "prose":
        got = "prose", ("debt %s closes with a Retire that names no runnable check. Retire: %s\n"
                        "Name a test file in backticks in the Retire line, or cite a passing run in the PR body: `%s: %s -- <run URL>`. A cite added after the CI run needs a new push to count."
                        % (slug, text or "(no Retire line)", CITE, slug))
    else:
        got = got[0], "debt %s: %s" % (slug, got[1])
    return Finding(slug, *got)


def check(wt, base_ref, head="HEAD", hang=_nowindow.HANG_SECONDS_DEFAULT, pr_body="", run_state=None, isolate=False):
    """[Finding] for each debt that `head` closes against `base_ref` and whose Retire step does not hold. Raises Unknown.
    run_state(url) -> (conclusion, head sha) of a workflow run, or raises.
    isolate: run each test in its own scratch worktree of `head` (the merge tool and the CLI do), so nothing it writes reaches `wt` or its main checkout but through a linked `node_modules` (link_packages);
    off, a test runs in `wt` itself."""
    got = closes(wt, base_ref, head)
    if not got:
        return []
    debt, closed, head, mb, tracked = got
    cited = cites(pr_body)
    found, ran = [], {}
    for old, new in closed:
        one = judge_close(wt, base_ref, head, mb, tracked, debt, old, new, cited, run_state, isolate, hang, ran)
        if isinstance(one, Finding):
            found.append(one)
    return found


def retired(wt, base_ref, head="HEAD", pr_body="", run_state=None, isolate=False, hang=_nowindow.HANG_SECONDS_DEFAULT, paths=None):
    """{debt path at base: reason} for each deleted debt whose slug the PR body cites and whose judgment gives no Finding (the
    silent-undo check excuses that path's delete). A rename out of the folder is no delete: the file's lines live on at the new
    path. paths, when given, limits the judged closes: an unflagged or uncited close is never judged, so its run is never read.
    Raises Unknown."""
    cited = cites(pr_body)
    got = closes(wt, base_ref, head) if cited else None
    if not got:
        return {}
    debt, closed, head, mb, tracked = got
    res, ran = {}, {}
    for old, new in closed:
        slug = os.path.basename(old)[:-3]
        if new == old and slug in cited and (paths is None or old in paths) and judge_close(wt, base_ref, head, mb, tracked, debt, old, new, cited, run_state, isolate, hang, ran) is None:
            res[old] = "%s: %s -- %s, the debt-close check holds" % (CITE, slug, cited[slug])
    return res


def say(line):
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(enc, "backslashreplace").decode(enc))


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--upstream", default="origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--strict", action="store_true", help="unknown exits 1 (also when env CI is set)")
    ap.add_argument("--repo", default=os.getcwd())
    a = ap.parse_args(argv)
    body = event_body(os.environ.get("GITHUB_EVENT_PATH", ""))
    try:
        found = check(a.repo, a.upstream, a.head, pr_body=body or "", run_state=gh_run_state, isolate=True)
    except Unknown as e:
        say("debt-retire: UNKNOWN: %s" % e)
        return 1 if (a.strict or os.environ.get("CI")) else 0
    unread = [f for f in found if f.kind == "prose"] if body is None else []  # no body read: a cite may exist, so the close is unproven, not refused
    for f in found:
        if f not in unread:
            say("debt-retire: FAIL (%s): %s" % (f.kind, f.text))
    for f in unread:
        say("debt-retire: UNKNOWN: debt %s names no runnable check, and the PR body was not read (no pull request event file), so a Retire-run cite is unproven" % f.slug)
    if len(unread) < len(found):
        return 1
    return 1 if unread and (a.strict or os.environ.get("CI")) else 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
