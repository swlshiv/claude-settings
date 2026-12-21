#!/usr/bin/env python3
"""Prose judge cases of the merge tool (decision merge-split-by-family): the classes that run the prose judge and the where-else judge,
and their prompts.

Run: python3 merge/test_merge_prose_judge.py
One class: python3 merge/test_merge_prose_judge.py ProseJudge

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers, constants and the model guard come from test_merge by name. setUpModule stands in what
test_merge's own setUpModule stands in, so a case here cannot start `claude -p`.
Cost: the same process as test_merge.py, with its import-time setup.
"""
import inspect
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import types
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
import decision_watch  # noqa: E402  the one model caller (hooks/decision_watch.py): the stub and guard patch its names
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
from test_merge import (  # noqa: E402
    CONFIG, ModelStarted, REAL_INVOKE_MODEL, REAL_RUN, SECTION_ON_MAIN, base_model_stub, cpu_wait, disk_floor,
    guarded_run, head_takes_base, install_model_guard, is_claude_start, put, put_base_config, record, sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


# The report-only model judge at merge. The merge reads each governed Markdown file at head, selects a file whose line
# cites a changed backing file (lint/stale_cites.py backed_lines), and sends it to decision_watch.invoke_model once. The
# report names each line the model judges stale or unbacked. A model error or timeout reads UNKNOWN. Nothing it says
# refuses a merge. The named cap constant is merge.PROSE_JUDGE_MAX_CALLS; a case patches it to PROSE_CAP.
PROSE = "docs/notes/cloud.md"  # governed prose outside the decision folder, so only a read of every file at head finds it


CITE_DOC = "# Cloud notes\n\nCloud sessions cannot push to main (read src/widget.py:4).\n"  # the cite is on line 3


PLAIN_DOC = "# Plain notes\n\nA note with no cite.\n"


BACKING = "src/widget.py"


BACKING_TEXT = "a = 1\nb = 2\nc = 3\nd = 4\n"


CAP_NAME = "PROSE_JUDGE_MAX_CALLS"


PJ_UNBOUND = "merge.py binds no _pj: the prose judge family has not moved to merge/merge_prose_judge.py, so a patch through merge._pj reaches nothing"


PROSE_CAP = 2


SECTION_PATH = "tests/guard/s00442-lane-title.py"


def timed_out(prompt):
    return None, "model subprocess timed out"


def route(where_else):
    """A JudgeStub answer: the where-else prompt, the one that names SECTION_PATH, goes to `where_else`; every prose line is held."""
    def answer(prompt):
        if SECTION_PATH in prompt:
            return where_else(prompt)
        numbers = [int(n) for n in re.findall(r"^Line (\d+): ", prompt, re.M)]
        return {"verdicts": [{"line": n, "verdict": "holds", "why": "w"} for n in numbers]}, None
    return answer


GONE_DOC = "# Cloud notes\n\nCloud sessions cannot push to main (read src/gone.py:4).\n"  # the cite is on line 3, and src/gone.py is not at head


class JudgeStub:
    """Stands in for decision_watch.invoke_model. `answer(prompt)` gives (verdict, error), or raises. Each call's prompt is
    kept, so a case reads what the judge sent as well as what it got back."""
    def __init__(self, answer):
        self.answer, self.prompts, self.shapes = answer, [], []

    def __call__(self, prompt, *args, **kwargs):
        self.prompts.append(prompt)
        self.shapes.append(kwargs.get("shape"))
        return self.answer(prompt)


# The packed judge (the packing pick, 04:00 CST Nov 24 2026): the lines of every selected file pack into at most PROSE_JUDGE_MAX_CALLS
# calls, each of at most CALL_BYTES UTF-8 bytes. A packed line is labelled `<path>:<N>`, and each verdict names its path and line.
PACK_PICK = "the packing pick, 04:00 CST Nov 24 2026"  # cited in the failure message of each case the pick changed


CALL_BYTES = 24000  # UTF-8 bytes one judge prompt may hold, excerpts included


JUDGE_TIMEOUT = 300  # seconds one judge call runs under. The judge passes it to invoke_model; no other caller does


RENDEZVOUS_WAIT = 10  # seconds a judge call waits for its peers: a deadlock guard, never a timing assert. The run it guards takes milliseconds


TAGGED_FILLER = "and the reason is written out in full so that a reader can check it. " * 3  # about 360 bytes of a tagged line in a prompt


JUDGED_LABEL = re.compile(r"^(\S+?):(\d+)[: ]", re.M)  # `<path>:<N>` at a row's start: one judged line of a packed prompt


CALL_LINES = 50  # cited lines in each file of three_call_files: about 60 lines of that size fit one call, so three such files make three calls


CALL_VERDICTS = {7: ("stale", "the cited file says otherwise"), 14: ("unbacked", "no cited file backs it"),
                 35: ("stale", "the cited file says otherwise"), 42: ("unbacked", "no cited file backs it"),
                 49: ("stale", "the cited file says otherwise")}  # the verdicts three_call_files' lines get, by line number; every other line holds


def tagged_doc(tags):
    """A Markdown file of a heading and one cited line per tag. Each line opens with its tag, so a case counts the lines a call holds by tag:
    a line number repeats across files, a tag does not."""
    rows = ["%s: cloud sessions cannot push to main. %s(read src/widget.py:4)." % (tag, TAGGED_FILLER) for tag in tags]
    return "# Cloud notes\n\n" + "\n".join(rows) + "\n"


def tags_in(prompt):
    """The tag each tagged line of a judge prompt opens with, in order, whatever the row's label."""
    return re.findall(r"(\S+): cloud sessions cannot push to main\.", prompt)


def judged_pairs(prompt):
    """(path, line) for each line a judge prompt asks about, in order: the `<path>:<N>` label of each line of a packed prompt, else the
    `File:` path and the `Line N:` rows of a one-file prompt."""
    labelled = JUDGED_LABEL.findall(prompt)
    if labelled:
        return [(path, int(number)) for path, number in labelled]
    head = re.search(r"^File: (.+)$", prompt, re.M)
    if head is None:
        return []
    return [(head.group(1), int(number)) for number in re.findall(r"^Line (\d+): ", prompt, re.M)]


def answering(verdict_of):
    """The one stub answer. `verdict_of(path, line)` gives (verdict, why) for a line the prompt asks about, or None to leave it out of the reply.
    Each entry names its path and line, so two files' line 3 read apart."""
    def answer(prompt):
        rows = []
        for path, number in judged_pairs(prompt):
            got = verdict_of(path, number)
            if got is not None:
                rows.append({"path": path, "line": number, "verdict": got[0], "why": got[1]})
        return {"verdicts": rows}, None
    return answer


def verdict_for(line, verdict, why="the cited file says otherwise"):
    """An answer that judges line `line` of each file the prompt asks about. Every other line is left out of the reply, so it reads skipped."""
    return answering(lambda path, number: (verdict, why) if number == line else None)


holds_every_line = answering(lambda path, number: ("holds", "the cited file agrees"))


def three_call_files():
    """Three governed files of CALL_LINES cited lines each, on lines 3 to 52. They pack into three calls, the last one short."""
    return {p: tagged_doc(["%s-l%03d" % (x, n) for n in range(1, CALL_LINES + 1)]) for p, x in zip((LANE_A, LANE_B, LANE_C), "abc")}


def call_verdict(path, number):
    """The verdict of one line of three_call_files: its CALL_VERDICTS entry, else holds."""
    return CALL_VERDICTS.get(number, ("holds", "the cited file agrees"))


def finding_lines(out):
    """The printed finding lines of the prose judge, in print order."""
    return [line for line in out.splitlines() if line.startswith("merge: #7 prose judge, ")]


def expected_findings(skip=()):
    """The finding lines three_call_files prints, in file order, with the (path, line) rows in `skip` left out."""
    return ["merge: #7 prose judge, %s:%d %s: %s" % (p, n, CALL_VERDICTS[n][0], CALL_VERDICTS[n][1])
            for p in (LANE_A, LANE_B, LANE_C) for n in sorted(CALL_VERDICTS) if (p, n) not in skip]


def rendezvous(barrier, answer):
    """An answer that waits at `barrier` for its peer calls, then gives `answer`'s reply. A call that waits alone breaks the barrier."""
    def waited(prompt):
        barrier.wait()
        return answer(prompt)
    return waited


def failing_job(failure):
    """An answer that gives `failure` to the call holding the last line of LANE_C, and the three_call_files verdicts to the other calls."""
    judged = answering(call_verdict)

    def answer(prompt):
        if (LANE_C, CALL_LINES + 2) in judged_pairs(prompt):
            return failure(prompt)
        return judged(prompt)
    return answer


def raises(exc):
    def answer(prompt):
        raise exc
    return answer


def replies_with(stdout, returncode=0, stderr=""):
    """A `claude` start that exits with `returncode` and the given output, as the subprocess result invoke_model reads."""
    def answer(args):
        return types.SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return answer


def judge_lines(out, path, word):
    """The output lines that name `path` and carry `word`. A case pins a verdict on the line that names the file."""
    return [line for line in out.splitlines() if path in line and word in line]


UNKNOWN_CAUSES = ("timed out", "model error", "no readable verdict", "past the call cap", "skipped by the reply")  # the fixed buckets, in the order a count line lists them


def prose_unknown_lines(out):
    """The merge's prose-judge UNKNOWN lines. Other steps of a merge print UNKNOWN too, so a case reads only these."""
    return [line for line in out.splitlines() if "prose judge" in line and "UNKNOWN" in line]


TOTAL_PREFIX = "merge: #7 prose judge total"  # opens the judge's last report line, which prints only when a line is stale, unbacked or unknown


TOTAL_LINE = re.compile(r"^merge: #7 prose judge total: (\d+) stale, (\d+) unbacked, (\d+) unknown, (\d+) not judged$")


def flag_posts(posted):
    """The (n, body) pairs of `posted` whose body opens with the judge flags marker. Other steps of a merge post comments too."""
    return [(n, body) for n, body in posted if body.startswith("<!-- merge-flags -->")]


def prose_report(out):
    """The prose judge's report lines, in print order: each line that opens `merge: #7 prose judge`. Other steps print no such line."""
    return [line for line in out.splitlines() if line.startswith("merge: #7 prose judge")]


def judged_row(out, path, number):
    """The report lines of line `number` of `path`: its finding row or its unknown row. The trailing space keeps line 3 from matching line 30."""
    return [line for line in out.splitlines() if line.startswith("merge: #7 prose judge, %s:%d " % (path, number))]


def cited_lines(n):
    """A Markdown file of a heading and `n` lines that each cite src/widget.py:4, so every line is selected and judged."""
    return "# Cloud notes\n\n" + "Cloud sessions cannot push to main (read src/widget.py:4).\n" * n


class TimeoutSpy(JudgeStub):
    """A JudgeStub that also records the timeout each call runs under: the one the caller passed, else invoke_model's own default."""
    def __init__(self, answer):
        super().__init__(answer)
        self.timeouts = []

    def __call__(self, prompt, *args, **kwargs):
        bound = inspect.signature(REAL_INVOKE_MODEL).bind(prompt, *args, **kwargs)
        bound.apply_defaults()
        self.timeouts.append(bound.arguments["timeout"])
        return super().__call__(prompt, *args, **kwargs)


class ProseJudgeFixture(tm.Env):
    """The prose judge's fixtures: the merge run with a faked judge call, and the UNKNOWN count assertions. No test lives here: ProseJudge and
    ProseJudgeVerdicts each take this one home."""
    def setup_range(self, main_files, feat_files, links=None, later=None, renames=None, removes=()):
        """main gains `main_files` ({path: text}), so their lines are in no added line. Then feat removes the pending record
        (second.md, governed prose with no cite) and changes `feat_files`, and makes each `links` ({path: target}) a symlink to
        target. `removes` is a tuple of paths feat deletes too, each one main keeps, so the change deletes it. Feat then takes main's
        base, and `later` ({path: text}) is one more feat commit after that: the lines it adds to a prose file are selected through
        the diff base, and a cited line through the backing file it cites. `renames` ({old: new})
        is one more feat commit after the base too: a git mv of each old path to its new one."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        for path, text in main_files.items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "prose on main"); sh(o, "git", "push", "-q", "origin", "main")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "rm", "-q", "docs/decisions/second.md")
        for path in removes:
            sh(o, "git", "rm", "-q", path)
        for path, text in feat_files.items():
            put(os.path.join(o, path), text)
        for path, target in (links or {}).items():
            os.makedirs(os.path.dirname(os.path.join(o, path)), exist_ok=True)
            os.symlink(target, os.path.join(o, path))
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "feat: drop the pending record, change the backing")
        sh(o, "git", "push", "-q", "origin", "feat")
        head_takes_base(self)
        if later or renames:  # after the base is taken: a prose file that main and feat both add would conflict in head_takes_base's merge
            sh(o, "git", "fetch", "-q", "origin")
            sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
            for old, new in (renames or {}).items():
                sh(o, "git", "mv", old, new)  # the new path keeps the old text, so git reads a pure rename
            for path, text in (later or {}).items():
                put(os.path.join(o, path), text)
            sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "feat: move the prose file" if renames and not later else "feat: add lines to the prose")
            sh(o, "git", "push", "-q", "origin", "feat")

    def skip_unless_symlinks(self, target):
        """Skip the case when this host cannot make a symlink to `target` (a Windows host with no symlink right). setup_range makes one."""
        try:
            os.symlink(target, os.path.join(self.t, "probe-link"))
        except (OSError, NotImplementedError) as e:
            self.skipTest("this host cannot make a symlink: %s" % e)

    def plain_link_clone(self, files, links):
        """A clone under this case's folder whose checkout holds each `links` path ({path: target}) as a plain file of its target text, as Git for
        Windows with core.symlinks off writes a link. The index still holds each one as a symlink (mode 120000). `files` ({path: text}) are regular
        files committed beside them. -> the clone's path. A caller that makes a link skips first on a host that cannot make one."""
        src, dst = os.path.join(self.t, "linked-src"), os.path.join(self.t, "linked-clone")
        os.makedirs(src, exist_ok=True)
        sh(src, "git", "init", "-q")
        for path, text in files.items():
            put(os.path.join(src, path), text)
        for path, target in links.items():
            os.makedirs(os.path.dirname(os.path.join(src, path)), exist_ok=True)
            os.symlink(target, os.path.join(src, path))
        sh(src, "git", "add", "-A")
        sh(src, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "linked files")
        sh(self.t, "git", "clone", "-q", "-c", "core.symlinks=false", src, dst)
        return dst

    def run_capped(self, cap=PROSE_CAP):
        """The merge with the cap at `cap`, or at the default PROSE_JUDGE_MAX_CALLS when `cap` is None. -> (rc, out)."""
        if cap is None:
            return self.run_merge("7", "--confirm")
        self.assertTrue(hasattr(merge, "_pj"), PJ_UNBOUND)
        with unittest.mock.patch.object(merge._pj, CAP_NAME, cap):  # no create=True: a renamed constant fails here, not passes
            return self.run_merge("7", "--confirm")

    def judge(self, answer, cap=PROSE_CAP, stub_class=JudgeStub):
        """The merge with `answer` in place of invoke_model, at `cap` model calls (None: the default), through `stub_class`. -> (stub, rc, out)."""
        stub = stub_class(answer)
        with unittest.mock.patch.object(decision_watch, "invoke_model", stub):
            rc, out = self.run_capped(cap)
        return stub, rc, out

    def assert_unknown_count(self, out, k, causes):
        """The merge's one prose-judge UNKNOWN line. It opens `merge: #7 prose judge UNKNOWN:`, reads K lines not judged, and lists
        (count, cause) pairs in the fixed bucket order, with a zero bucket left out. The wording between those parts is not pinned."""
        lines = prose_unknown_lines(out)
        self.assertEqual(len(lines), 1, "prose-judge UNKNOWN lines: %d, want 1: one count line per merge\n%s" % (len(lines), out))
        line = lines[0]
        self.assertTrue(line.startswith("merge: #7 prose judge UNKNOWN:"), "the UNKNOWN line does not open the count line: %r" % line)
        found_k = re.search(r"(\d+) lines not judged", line)
        self.assertIsNotNone(found_k, "the UNKNOWN line has no `<K> lines not judged`: %r" % line)
        self.assertEqual(int(found_k.group(1)), k, "lines not judged: %s, want %d: %r" % (found_k.group(1), k, line))
        found = [(int(n), cause) for n, cause in re.findall(r"(\d+) (%s)\b" % "|".join(UNKNOWN_CAUSES), line)]
        self.assertEqual(found, causes, "causes in the UNKNOWN line: %r, want %r: %r" % (found, causes, line))

    def assert_unknown_total(self, out, k):
        """The merge's one prose-judge UNKNOWN line reads K lines not judged, and its buckets, each one of UNKNOWN_CAUSES, add up to K. The
        wording between those parts is not pinned. A case that needs one named bucket uses assert_unknown_count."""
        lines = prose_unknown_lines(out)
        self.assertEqual(len(lines), 1, "prose-judge UNKNOWN lines: %d, want 1: one count line per merge\n%s" % (len(lines), out))
        found_k = re.search(r"(\d+) lines not judged", lines[0])
        self.assertIsNotNone(found_k, "the UNKNOWN line has no `<K> lines not judged`: %r" % lines[0])
        self.assertEqual(int(found_k.group(1)), k, "lines not judged: %s, want %d: %r" % (found_k.group(1), k, lines[0]))
        buckets = [int(n) for n, _ in re.findall(r"(\d+) (%s)\b" % "|".join(UNKNOWN_CAUSES), lines[0])]
        self.assertEqual(sum(buckets), k, "the causes in the UNKNOWN line add to %d, want %d: %r" % (sum(buckets), k, lines[0]))

    def assert_total(self, out, stale=None, unbacked=None, unknown=None, not_judged=None):
        """The judge's last report line is the total, `merge: #7 prose judge total: S stale, U unbacked, K unknown, N not judged`: the counts over
        every line the judge selected, past the finding cap too. A count given as None is not pinned."""
        lines = prose_report(out)
        self.assertTrue(lines, "the merge printed no prose-judge line\n" + out)
        found = TOTAL_LINE.match(lines[-1])
        self.assertIsNotNone(found, "the judge's report does not end with the total line; its last line is %r\n%s" % (lines[-1], out))
        names = ("stale", "unbacked", "unknown", "not judged")
        for name, have, want in zip(names, map(int, found.groups()), (stale, unbacked, unknown, not_judged)):
            if want is not None:
                self.assertEqual(have, want, "the total line counts %d %s, want %d: %r\n%s" % (have, name, want, lines[-1], out))

    def flags_post_raises(self, exc):
        """The merge with a stale verdict, and host.post_comment raising `exc` on the judge flags comment alone: any other post goes through.
        -> (rc, out, tries), where tries holds the pull request number of each flags post the merge tried."""
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        real, tries = self.host.post_comment, []

        def post(n, body):
            if flag_posts([(n, body)]):
                tries.append(n)
                raise exc
            return real(n, body)
        with unittest.mock.patch.object(self.host, "post_comment", post):
            stub, rc, out = self.judge(verdict_for(3, "stale"))
        return rc, out, tries

    def assert_flags_post_failure_kept_merge(self, rc, out, tries):
        """A failed judge flags post: the total line printed, the post tried once on #7, one `merge: #7 judge flags not saved` line, the exit
        code as it was, and the merge landed."""
        self.assert_total(out, stale=1)
        self.assertEqual(tries, [7], "the judge flags comment was tried on %s, want once on #7: the merge did not try the post\n%s" % (tries, out))
        saved = [line for line in out.splitlines() if line.startswith("merge: #7 judge flags not saved")]
        self.assertEqual(len(saved), 1, "lines that open `merge: #7 judge flags not saved`: %d, want 1 for one failed post\n%s" % (len(saved), out))
        self.assertEqual(rc, 0, "a failed judge flags post changed the exit code: %r\n%s" % (rc, out))
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land after the judge flags post failed\n%s" % out)

    def real_judge(self, reply=None, claude=None, isolation=None):
        """The merge through the real invoke_model and its parse. Each `claude` start is answered in this process: by `claude(args)` when
        given, a function that returns a result or raises, else by an envelope whose result text is `reply`. `isolation`, when given,
        stands in for _judge_isolation: a function of no arguments that returns (cwd, env) or raises. Every other program goes to the
        real runner, so git still runs. Call after setup_range. -> (claude starts, rc, out)."""
        answer = claude or replies_with(json.dumps({"result": reply}))
        real_run, claude_calls = decision_watch._nowindow.run, []

        def run(args, **kwargs):
            if is_claude_start(args):
                claude_calls.append(args)
                return answer(args)
            return real_run(args, **kwargs)

        scratch = tempfile.mkdtemp(dir=self.t)  # the real invoke_model removes its own scratch folder; this one is inside the case's folder
        with unittest.mock.patch.object(decision_watch, "invoke_model", REAL_INVOKE_MODEL), \
                unittest.mock.patch.object(decision_watch, "_judge_isolation", isolation or (lambda: (scratch, {}))), \
                unittest.mock.patch.object(decision_watch._nowindow, "run", run):
            rc, out = self.run_capped()
        return claude_calls, rc, out

    def merge_interrupted(self, where, exc):
        """The merge with afterMerge set, and `exc` raised where `where` names: "model" is the model call, "plan" is the judge's plan
        read under the merge lock. -> (times the raise was reached, origin main before the merge, output)."""
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["echo ran > after.txt"]))
        put_base_config(self, json.dumps(cfg))
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        reached = []

        def interrupt(*args, **kwargs):
            reached.append(args)
            raise exc
        owner, name = (decision_watch, "invoke_model") if where == "model" else (merge._pj, "prose_judge_lines")
        before, out, err = self.head("main"), io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(owner, name, interrupt):
            try:
                self.run_merge("7", "--confirm", stdout=out, stderr=err)
            except (SystemExit, KeyboardInterrupt):  # the interrupt left merge.main: the case reads the state it left behind
                pass
        return len(reached), before, out.getvalue() + err.getvalue()

    def assert_interrupt_leaves_merge_whole(self, where, exc):
        reached, before, out = self.merge_interrupted(where, exc)
        self.assertEqual(reached, 1, "the %s interrupt was reached %d times, want 1: the case did not hit its seam\n%s" % (where, reached, out))
        self.assertNotEqual(self.head("main"), before, "origin main did not move: the merge did not land before the interrupt\n" + out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), self.head("main"),
                         "local main did not move to the merge commit: the interrupt came before ff_main\n" + out)
        self.assertTrue(os.path.exists(os.path.join(self.co, "after.txt")), "afterMerge did not run: the interrupt came before it\n" + out)
        self.assertNotIn("refs/heads/feat", self.refs(), "origin feat is still there: the interrupt came before cut_branch\n" + out)
        self.assertFalse(self.lock_ref(), "the merge lock is still held after the interrupt\n" + out)


class ProseJudge(ProseJudgeFixture):
    def test_a_changed_backing_file_selects_the_line_that_cites_it(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: one prose file cites the changed %s" % (len(stub.prompts), BACKING))
        self.assertIn(PROSE, stub.prompts[0], "the call does not name %s" % PROSE)
        self.assertIn("cannot push to main", stub.prompts[0], "the call does not carry the cited line")
        self.assertIn("read %s:4" % BACKING, stub.prompts[0], "the call does not carry what the line cites")

    def test_one_model_call_per_selected_file(self):
        # Re-pointed by the packing pick (PACK_PICK): the selected files' lines share calls, so two files make one call.
        names = ("docs/notes/a.md", "docs/notes/b.md")
        plain = "docs/notes/plain.md"  # no cite: never selected
        self.setup_range({names[0]: CITE_DOC, names[1]: CITE_DOC, plain: PLAIN_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "holds"), cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: two prose files pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        sent = {p for p in names + (plain,) if any(p in prompt for prompt in stub.prompts)}
        self.assertEqual(sent, set(names), "the calls name %s, want the two selected files only" % sorted(sent))

    def test_past_the_cap_the_rest_read_unknown(self):
        # Re-pointed by the packing pick (PACK_PICK): three files of 100 cited lines under a cap of two calls. Both calls are made, one holds
        # lines of two files, and every line the two calls do not hold is counted on the past-cap line.
        names = ("docs/notes/a.md", "docs/notes/b.md", "docs/notes/c.md")
        self.setup_range({p: tagged_doc(["%s-l%03d" % (x, n) for n in range(1, 101)]) for p, x in zip(names, "abc")}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line)
        self.assertEqual(len(stub.prompts), PROSE_CAP, "model calls: %d, want the cap %d (%s)" % (len(stub.prompts), PROSE_CAP, PACK_PICK))
        self.assertTrue(any(len({p for p, _ in judged_pairs(prompt)}) > 1 for prompt in stub.prompts),
                        "no call holds lines of two files: the calls are per file (%s)" % PACK_PICK)
        unjudged = 300 - len([t for prompt in stub.prompts for t in tags_in(prompt)])
        self.assertGreater(unjudged, 0, "every line went into the calls, so none is counted past the cap")
        self.assert_unknown_count(out, unjudged, [(unjudged, "past the call cap")])
        self.assertEqual(rc, 0, out)

    def test_five_small_files_fit_in_one_model_call(self):
        # Five files of one cited line each are far under one call's budget, so one call judges them all. One call per file would make
        # three calls at the default cap and count the other two files past it.
        tags = ["%s-l1" % x for x in "abcde"]
        self.setup_range({"docs/notes/%s.md" % x: tagged_doc([tag]) for x, tag in zip("abcde", tags)}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the five files were not selected")
        self.assertEqual(len(stub.prompts), 1, "model calls: %d for five small files, want 1: they pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertEqual(sorted(t for p in stub.prompts for t in tags_in(p)), sorted(tags), "the one call does not hold each file's line once")
        self.assertEqual(prose_unknown_lines(out), [], "a line of the five files is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_two_files_with_the_same_line_number_each_get_their_own_verdict(self):
        # Packed: line 3 of LANE_A and line 3 of LANE_B share one call. Each verdict reads for its own file: A's line 3 is stale. B's line 3 cites
        # src/gone.py, which is not at head: a dead cite, not a source the tool left out, so B's unbacked verdict stays unbacked.
        self.setup_range({"docs/notes/base.md": PLAIN_DOC}, {LANE_A: CITE_DOC, LANE_B: GONE_DOC, BACKING: BACKING_TEXT})
        by_file = {LANE_A: ("stale", "the cited file says otherwise"), LANE_B: ("unbacked", "no cited file backs it")}
        stub, rc, out = self.judge(answering(lambda path, number: by_file[path] if number == 3 else None), cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two files share one call (%s)" % (len(stub.prompts), PACK_PICK))
        lines = out.splitlines()
        self.assertIn("merge: #7 prose judge, %s:3 stale: the cited file says otherwise" % LANE_A, lines, "A's line 3 does not carry its own verdict\n" + out)
        self.assertEqual(judged_row(out, LANE_B, 3), ["merge: #7 prose judge, %s:3 unbacked: no cited file backs it" % LANE_B],
                         "B's line 3 does not stay unbacked for the cited file that is not at head\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_file_past_one_call_budget_splits_across_two_calls_with_each_line_once(self):
        # 92 lines of about 360 bytes are more than one call's budget. The file splits at a line boundary: two calls, each line in one.
        tags = ["big-l%02d" % n for n in range(1, 93)]
        self.setup_range({PROSE: tagged_doc(tags)}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the file was not selected")
        self.assertEqual(len(stub.prompts), 2, "model calls: %d for one file of 92 long lines, want 2: the file splits at a line boundary (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertEqual(sorted(t for p in stub.prompts for t in tags_in(p)), sorted(tags), "the calls do not hold each line of the file exactly once")
        self.assertEqual(prose_unknown_lines(out), [], "a line of the file is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_lines_no_call_holds_are_counted_on_the_past_cap_line(self):
        # 400 lines of about 360 bytes are more than three calls hold. A line that fits no call is counted on the past-cap line, never dropped.
        tags = ["cap-l%03d" % n for n in range(1, 401)]
        self.setup_range({PROSE: tagged_doc(tags)}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the file was not selected")
        judged = [t for p in stub.prompts for t in tags_in(p)]
        self.assertEqual(len(set(judged)), len(judged), "a line is in two calls")
        self.assertLess(len(judged), len(tags), "all 400 lines went into calls, so none is counted on the past-cap line: the calls are not bounded (%s)" % PACK_PICK)
        unjudged = len(tags) - len(judged)
        self.assert_unknown_count(out, unjudged, [(unjudged, "past the call cap")])
        self.assertEqual(rc, 0, out)

    def test_a_batch_55_shaped_merge_judges_every_line_within_the_cap(self):
        # Three small files sort before one 92-line file. Judged one call per file, the big file sits past the cap. Packed, every line is judged.
        small = {"docs/notes/%s-small.md" % x: tagged_doc(["%s-l1" % x, "%s-l2" % x]) for x in "abc"}
        big = {"docs/notes/z-big.md": tagged_doc(["big-l%02d" % n for n in range(1, 93)])}
        expected = sorted(["%s-l%d" % (x, n) for x in "abc" for n in (1, 2)] + ["big-l%02d" % n for n in range(1, 93)])
        self.setup_range({**small, **big}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the files were not selected")
        self.assertLessEqual(len(stub.prompts), merge.PROSE_JUDGE_MAX_CALLS, "model calls: %d, want at most the cap of %d" % (len(stub.prompts), merge.PROSE_JUDGE_MAX_CALLS))
        judged = sorted(t for p in stub.prompts for t in tags_in(p))
        self.assertEqual(judged, expected, "lines judged: %d of %d, want all: the big file sits past the call cap (%s)" % (len(judged), len(expected), PACK_PICK))
        self.assertEqual(prose_unknown_lines(out), [], "a line is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_line_alone_over_one_call_budget_is_cut_into_a_call_within_the_budget(self):
        # One line of about 100 KB is over any one call's budget. Its rows are cut with the cut marker, so its call stays within the
        # budget, and every line, the 100 KB one included, is judged once.
        huge = "huge-l1: cloud sessions cannot push to main. " + "the reason is written out in full, " * 3000 + "(read src/widget.py:4)."
        small = ["small-l%d" % n for n in (1, 2, 3)]
        doc = "# Cloud notes\n\n" + huge + "\n" + "\n".join("%s: cloud sessions cannot push to main. (read src/widget.py:4)." % t for t in small) + "\n"
        self.setup_range({PROSE: doc}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the file was not selected")
        for prompt in stub.prompts:
            size = len(prompt.encode("utf-8"))
            self.assertLessEqual(size, CALL_BYTES, "a call of %d bytes, want at most the budget of %d bytes: a line over one budget is cut, never sent whole (%s)" % (size, CALL_BYTES, PACK_PICK))
        holding = [p for p in stub.prompts if "huge-l1" in tags_in(p)]
        self.assertEqual(len(holding), 1, "calls holding the 100 KB line: %d, want 1" % len(holding))
        self.assertIn("row cut at", holding[0], "the call holding the 100 KB line has no cut marker: its rows were not cut")
        self.assertEqual(sorted(t for p in stub.prompts for t in tags_in(p)), sorted(["huge-l1"] + small), "a line is not in exactly one call")
        self.assertEqual(prose_unknown_lines(out), [], "a line is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_no_built_prompt_goes_over_the_call_byte_budget_even_for_a_lone_line(self):
        # Packed: one line of about 100 KB, then 30 lines of about 360 bytes. Each built prompt holds at most CALL_BYTES UTF-8 bytes,
        # a line over the budget alone included.
        huge = "huge-l1: cloud sessions cannot push to main. " + "the reason is written out in full, " * 3000 + "(read src/widget.py:4)."
        tags = ["small-l%02d" % n for n in range(1, 31)]
        rows = [huge] + ["%s: cloud sessions cannot push to main. %s(read src/widget.py:4)." % (tag, TAGGED_FILLER) for tag in tags]
        self.setup_range({PROSE: "# Cloud notes\n\n" + "\n".join(rows) + "\n"}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the file was not selected")
        for prompt in stub.prompts:
            size = len(prompt.encode("utf-8"))
            self.assertLessEqual(size, CALL_BYTES, "a call of %d bytes, want at most the budget of %d bytes (%s)" % (size, CALL_BYTES, PACK_PICK))
        self.assertEqual(sorted(t for p in stub.prompts for t in tags_in(p)), sorted(["huge-l1"] + tags), "a line is not in exactly one call")
        self.assertEqual(prose_unknown_lines(out), [], "a line is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_non_ASCII_line_over_the_call_budget_is_cut_within_the_budget(self):
        # One line of 13,000 e-acute characters is 26,000 UTF-8 bytes, over one call's budget on its own. Its call stays within the budget,
        # the cut keeps whole characters, and each line is judged once.
        accents = "accent-l1: cloud sessions cannot push to main. " + "é" * 13000 + " (read src/widget.py:4)."
        doc = "# Cloud notes\n\n" + accents + "\nsmall-l1: cloud sessions cannot push to main. (read src/widget.py:4).\n"
        self.setup_range({PROSE: doc}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertTrue(stub.prompts, "no model call: the file was not selected")
        for prompt in stub.prompts:
            size = len(prompt.encode("utf-8"))
            self.assertLessEqual(size, CALL_BYTES, "a call of %d bytes, want at most the budget of %d bytes (%s)" % (size, CALL_BYTES, PACK_PICK))
            self.assertNotIn("�", prompt, "a call holds a replacement character: the cut split a character")
        self.assertEqual(sorted(t for p in stub.prompts for t in tags_in(p)), ["accent-l1", "small-l1"], "a line is not in exactly one call")
        self.assertEqual(prose_unknown_lines(out), [], "a line is not judged\n" + out)
        self.assertEqual(rc, 0, out)

    def test_the_packed_budget_is_the_named_24000_bytes(self):
        # Every budget case above holds each call to CALL_BYTES, the pick's 24000 UTF-8 bytes. The merge names that budget.
        self.assertEqual(getattr(merge, "PROSE_JUDGE_CALL_BYTES", None), CALL_BYTES, "merge.PROSE_JUDGE_CALL_BYTES is not the named %d-byte budget (%s)" % (CALL_BYTES, PACK_PICK))

    def test_the_three_judge_calls_run_at_once(self):
        # Three files pack into three calls, and each call waits at one barrier of three. The barrier passes only when all three calls are in flight at once.
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        barrier = threading.Barrier(3, timeout=RENDEZVOUS_WAIT)
        stub, rc, out = self.judge(rendezvous(barrier, answering(call_verdict)), cap=None)
        self.assertEqual(len(stub.prompts), 3, "model calls: %d, want 3: three files of %d lines make three calls (%s)" % (len(stub.prompts), CALL_LINES, PACK_PICK))
        self.assertFalse(barrier.broken, "the three judge calls did not overlap: one waited alone until the barrier broke\n" + out)
        self.assertEqual(prose_unknown_lines(out), [], "a call read UNKNOWN: it did not reach the barrier with its peers\n" + out)
        self.assertEqual(rc, 0, out)

    def test_each_judge_call_runs_under_a_300_second_timeout(self):
        # A full call takes about 195 s, past MODEL_TIMEOUT (120 s), so each judge call passes 300 s to invoke_model. The caller with no
        # timeout keeps MODEL_TIMEOUT (test_a_caller_with_no_timeout_keeps_model_timeout).
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        spy = TimeoutSpy(answering(call_verdict))
        with unittest.mock.patch.object(decision_watch, "invoke_model", spy):
            rc, out = self.run_capped(cap=None)
        self.assertEqual(len(spy.prompts), 3, "model calls: %d, want 3 (%s)" % (len(spy.prompts), PACK_PICK))
        self.assertEqual(spy.timeouts, [JUDGE_TIMEOUT] * 3, "invoke_model ran the judge's calls under %s s, want 300 s each (%s)" % (spy.timeouts, PACK_PICK))
        self.assertEqual(rc, 0, out)

    def test_the_report_reads_in_file_order_whatever_order_the_calls_finish(self):
        # The first file's call finishes last, the middle one next, the last file's call first. Each waits for the call that finishes before it.
        # The findings still print in file order, the same lines the sequential run prints.
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        done, last_done, middle_done = [], threading.Event(), threading.Event()

        def finish_in_reverse(prompt):
            rows = judged_pairs(prompt)
            if (LANE_A, 3) in rows:
                name, waits_for, sets = "first", middle_done, None
            elif (LANE_C, CALL_LINES + 2) in rows:
                name, waits_for, sets = "last", None, last_done
            else:
                name, waits_for, sets = "middle", last_done, middle_done
            if waits_for is not None and not waits_for.wait(RENDEZVOUS_WAIT):
                raise RuntimeError("the call that should finish before this one did not finish")
            done.append(name)
            if sets is not None:
                sets.set()
            return answering(call_verdict)(prompt)

        stub, rc, out = self.judge(finish_in_reverse, cap=None)
        self.assertEqual(len(stub.prompts), 3, "model calls: %d, want 3" % len(stub.prompts))
        self.assertEqual(done, ["last", "middle", "first"], "the calls finished as %s, want last, middle, first: the calls did not overlap, so the finish order was not forced" % done)
        self.assertEqual(prose_unknown_lines(out), [], "a call read UNKNOWN\n" + out)
        self.assertEqual(finding_lines(out), expected_findings(), "the findings do not read in file order as the sequential run does\n" + out)
        self.assertEqual(rc, 0, out)

    def assert_one_call_unknown(self, stub, out, cause):
        # The call that holds the last line of LANE_C reads its lines UNKNOWN under `cause`, as one count line. The other calls' verdicts stand.
        self.assertEqual(len(stub.prompts), 3, "model calls: %d, want 3 (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertTrue(any(len({p for p, _ in judged_pairs(prompt)}) > 1 for prompt in stub.prompts),
                        "no call holds lines of two files: the calls are per file (%s)" % PACK_PICK)
        failed = [p for p in stub.prompts if (LANE_C, CALL_LINES + 2) in judged_pairs(p)]
        self.assertEqual(len(failed), 1, "calls holding the failing line: %d, want 1" % len(failed))
        rows = set(judged_pairs(failed[0]))
        self.assert_unknown_count(out, len(rows), [(len(rows), cause)])
        self.assertEqual(finding_lines(out), expected_findings(skip=rows), "the other calls' verdicts did not stand: the findings differ from the fixture outside the failed call\n" + out)

    def test_a_call_that_raises_turns_only_its_own_lines_unknown(self):
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(failing_job(raises(RuntimeError("the model fell over"))), cap=None)
        self.assert_one_call_unknown(stub, out, "model error")
        self.assertEqual(rc, 0, out)

    def test_a_call_that_times_out_turns_only_its_own_lines_unknown(self):
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(failing_job(lambda prompt: (None, decision_watch.MODEL_TIMEOUT_ERROR)), cap=None)
        self.assert_one_call_unknown(stub, out, "timed out")
        self.assertEqual(rc, 0, out)

    def test_a_caller_with_no_timeout_keeps_model_timeout(self):
        # decision_watch.run calls `model_call(prompt)` with no timeout, so invoke_model's default applies: MODEL_TIMEOUT, 120 s.
        # The judge's 300 s never reaches that caller.
        seen, scratch = [], tempfile.mkdtemp(dir=self.t)

        def run(args, **kwargs):
            if is_claude_start(args):
                seen.append(kwargs.get("timeout"))
                return types.SimpleNamespace(returncode=0, stdout=json.dumps({"result": '{"verdict": "ALLOW"}'}), stderr="")
            return REAL_RUN(args, **kwargs)
        with unittest.mock.patch.object(decision_watch._nowindow, "run", run), \
                unittest.mock.patch.object(decision_watch, "_judge_isolation", lambda: (scratch, {})):
            REAL_INVOKE_MODEL("probe")
        self.assertEqual(decision_watch.MODEL_TIMEOUT, 120, "decision_watch.MODEL_TIMEOUT is not 120 s")
        self.assertEqual(seen, [120], "the caller with no timeout ran claude under %s s, want MODEL_TIMEOUT 120 s" % seen)

    def test_a_claude_start_by_full_path_is_answered_by_the_fake(self):
        # decision_watch._program hands a full path when claude is on PATH, so the fake must answer that start too. Scope first: under
        # the patch, _program returns the full path for claude; then the case reads what the fake answered.
        full = os.path.join(self.t, "bin", "claude")
        real_program = decision_watch._program
        reply = json.dumps({"verdicts": [{"path": PROSE, "line": 3, "verdict": "holds", "why": "the cited file agrees"}]})
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        with unittest.mock.patch.object(decision_watch, "_program", lambda name, env: full if name == "claude" else real_program(name, env)):
            self.assertEqual(decision_watch._program("claude", {}), full, "scope: _program does not return the full path for claude")
            try:
                claude_calls, rc, out = self.real_judge(reply)
            except ModelStarted as refused:  # the guard refused the start: the fake did not answer it
                self.fail("the fake did not answer a claude start by full path: the guard refused it (%s)" % refused)
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1: the fake did not answer the full-path start" % len(claude_calls))
        self.assertEqual(claude_calls[0][0], full, "the fake answered a start that is not the full path")

    def test_two_lines_that_name_the_same_window_show_it_once_in_one_call(self):
        # Two lines of PROSE name run_all in NAMED, the same window of that file. One call holds both lines, and the window's row xs012
        # is in that call once: lines that name one window share one copy of it.
        same = "The runner is `%s` `run_all` and returns 3.\n" % NAMED
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, {PROSE: "# Named notes\n\n" + same + same, NAMED: numbered_source("xs", 30, named={12})})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two lines of one file are one call (%s)" % (len(stub.prompts), PACK_PICK))
        shown = stub.prompts[0].count("xs012")
        self.assertEqual(shown, 1, "the window's row xs012 is in the call %d times, want 1: lines that name one window share one copy (%s)" % (shown, PACK_PICK))
        self.assertEqual(rc, 0, out)

    def test_a_stale_verdict_names_the_file_and_line(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "stale"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertTrue(judge_lines(out, "%s:3" % PROSE, "stale"), "the report names no stale line at %s:3" % PROSE)

    def test_an_unbacked_verdict_names_the_file_and_line(self):
        # Control: the cited src/widget.py is shown, so the tool left nothing out and the verdict reads unbacked. The model's why says a file was
        # skipped for size. The tool decides from what it left out, never from the why, so the line still reads unbacked.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "unbacked", "merge/merge.py was skipped for size"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unbacked: merge/merge.py was skipped for size" % PROSE],
                         "the report does not name %s:3 as unbacked, or reads it some other way\n%s" % (PROSE, out))

    def test_a_holds_verdict_is_not_named(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertFalse([line for line in out.splitlines() if "%s:3" % PROSE in line], "the report names %s:3, which the model held" % PROSE)
        self.assertEqual(prose_unknown_lines(out), [], "a held line added an UNKNOWN line: the merge has no unjudged line")
        self.assertEqual([line for line in out.splitlines() if line.startswith(TOTAL_PREFIX)], [], "a merge with no stale, unbacked or unknown line printed a total line")
        self.assertEqual(flag_posts(self.host.posted), [], "a merge with no stale, unbacked or unknown line posted a judge flags comment")

    def test_a_stale_verdict_posts_one_judge_flags_comment_on_the_merged_pull_request(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "stale"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_total(out, stale=1)
        posts = flag_posts(self.host.posted)
        self.assertEqual(len(posts), 1, "judge flags comments posted: %d, want 1 for a merge whose judge reported a stale line\n%s" % (len(posts), out))
        self.assertEqual(posts[0][0], 7, "the judge flags comment went to #%d, want the merged #7" % posts[0][0])
        self.assertEqual(posts[0][1].splitlines(), ["<!-- merge-flags -->"] + prose_report(out),
                         "the comment body is not the marker line and then the report's lines\n%s" % out)

    def test_an_unknown_judge_line_posts_one_judge_flags_comment_on_the_merged_pull_request(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(timed_out)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, "timed out")])
        self.assert_total(out, not_judged=1)
        posts = flag_posts(self.host.posted)
        self.assertEqual(len(posts), 1, "judge flags comments posted: %d, want 1 for a merge whose judge left a line UNKNOWN\n%s" % (len(posts), out))
        self.assertEqual(posts[0][1].splitlines(), ["<!-- merge-flags -->"] + prose_report(out),
                         "the comment body is not the marker line and then the report's lines\n%s" % out)

    def test_a_judge_flags_post_that_stop_refuses_prints_one_not_saved_line_and_keeps_the_merge(self):
        self.assert_flags_post_failure_kept_merge(*self.flags_post_raises(merge.Stop("gh refused the comment")))

    def test_a_judge_flags_post_that_times_out_prints_one_not_saved_line_and_keeps_the_merge(self):
        self.assert_flags_post_failure_kept_merge(*self.flags_post_raises(subprocess.TimeoutExpired(["gh", "api"], 30)))

    def test_a_judge_flags_post_that_raises_oserror_prints_one_not_saved_line_and_keeps_the_merge(self):
        self.assert_flags_post_failure_kept_merge(*self.flags_post_raises(OSError("gh could not be run")))

    def test_a_stale_verdict_never_refuses_the_merge(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "stale"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land after a stale verdict")

    def test_an_unbacked_line_naming_a_file_skipped_for_size_reads_unknown(self):
        # Two lines name hooks/x.py, a file over 256 KB, so the tool skips its excerpt. The model says unbacked for each. Neither reads unbacked:
        # each reads unknown, with the reason the tool recorded. The second line's prompt piece is a note that the same lines are shown under the
        # first line, not the skip text, so both lines must read the tool's record of what it left out.
        same = "The runner is `%s` `run_all` and returns 3.\n" % NAMED
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, {PROSE: "# Named notes\n\n" + same + same, NAMED: "run_all " + "y" * (256 * 1024)})
        stub, rc, out = self.judge(answering(lambda path, number: ("unbacked", "no cited file backs the line") if number in (3, 4) else None))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two lines of one file are one call" % len(stub.prompts))
        self.assertIn("named path: %s skipped for size" % NAMED, stub.prompts[0], "scope: the prompt does not say %s was skipped for size" % NAMED)
        reason = "the named file %s skipped for size (over 256 KB)" % NAMED
        for number in (3, 4):
            self.assertEqual(judged_row(out, PROSE, number), ["merge: #7 prose judge, %s:%d unknown: %s" % (PROSE, number, reason)],
                             "line %d of %s does not read unknown for the skipped file\n%s" % (number, PROSE, out))
        self.assert_total(out, stale=0, unbacked=0, unknown=2)
        self.assertEqual(rc, 0, out)

    def test_a_stale_verdict_stays_stale_when_a_named_file_was_skipped_for_size(self):
        # Control: the line cites src/widget.py, which is shown, and names hooks/x.py, which the tool skips for size. A stale verdict is not made
        # unknown by a source the tool left out. Only an unbacked verdict is.
        line = "Cloud sessions cannot push to main (read %s:4), and `%s` `run_all` returns 3." % (BACKING, NAMED)
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, {PROSE: "# Cloud notes\n\n" + line + "\n", BACKING: BACKING_TEXT, NAMED: "run_all " + "y" * (256 * 1024)})
        stub, rc, out = self.judge(verdict_for(3, "stale"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertIn("named path: %s skipped for size" % NAMED, stub.prompts[0], "scope: the prompt does not say %s was skipped for size" % NAMED)
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 stale: the cited file says otherwise" % PROSE],
                         "the stale line does not stay stale when a named file was skipped\n" + out)
        self.assertEqual(prose_unknown_lines(out), [], "a line that names a skipped file added an UNKNOWN line\n" + out)
        self.assertEqual(rc, 0, out)

    def test_an_unbacked_line_whose_fourth_cited_file_is_over_the_call_budget_reads_unknown(self):
        # One line cites four changed files, each excerpt 40 rows of 300-character lines. Together they are over one call's budget, so the line is
        # cut to fit and the fourth cited file is left out of the call. The model says unbacked. The line reads unknown, with the reason the tool recorded.
        backs = {"src/b%d.py" % n: "".join("b%d-r%02d %s\n" % (n, r, "x" * 300) for r in range(1, 61)) for n in range(1, 5)}
        cites = " ".join("(read src/b%d.py:1-40)" % n for n in range(1, 5))
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, {PROSE: "# Cloud notes\n\nCloud sessions cannot push to main %s.\n" % cites, **backs})
        stub, rc, out = self.judge(verdict_for(3, "unbacked", "no cited file backs the line"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the one line is one call" % len(stub.prompts))
        self.assertIn("row cut at", stub.prompts[0], "scope: the line was not cut to fit one call's budget")
        self.assertNotIn("cited text of src/b4.py", stub.prompts[0], "scope: the call holds the fourth cited file, so nothing was left out of the call")
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unknown: the cited file src/b4.py is over the call budget" % PROSE],
                         "the line does not read unknown for the cited file the budget left out\n" + out)
        self.assert_total(out, stale=0, unbacked=0, unknown=1)
        self.assertEqual(rc, 0, out)

    def test_a_raised_error_reads_unknown(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(raises(RuntimeError("model host unreachable")))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertNotIn("model host unreachable", out, "the report prints the raised error's text, not a cause\n" + out)
        self.assert_unknown_count(out, 1, [(1, "model error")])

    def test_a_raised_error_never_refuses_the_merge(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(raises(RuntimeError("model host unreachable")))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land after the call raised")

    def test_a_timeout_reads_unknown_and_never_refuses(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(timed_out)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, "timed out")])
        self.assertEqual(rc, 0, out)

    def test_a_stale_verdict_travels_through_the_real_invoke_model(self):
        # The stub above stops at invoke_model. This case runs the real invoke_model and its parse: `claude` is answered in
        # this process, and every other program goes to the real runner, so git still runs. The child-process seams in
        # hooks/test_reply_judge.py and hooks/test_call_judge.py cannot reach the merge's own process.
        reply = json.dumps({"verdicts": [{"path": PROSE, "line": 3, "verdict": "stale", "why": "the cited file says otherwise"}]})  # a verdict names its path and line
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(reply)
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assertTrue(judge_lines(out, "%s:3" % PROSE, "stale"), "the report names no stale line at %s:3 through the real parse" % PROSE)

    def test_a_reply_in_the_wrong_shape_reads_every_selected_line_unknown(self):
        # The reply carries `findings` and `ok`, not `verdicts`. The real parse must refuse it, or its stale line reads through.
        reply = json.dumps({"ok": True, "findings": [{"line": 3, "verdict": "stale", "why": "x"}]})
        self.setup_range({PROSE: TWO_CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(reply)
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        # The real parse refuses this shape and returns a "model result" error, which reads as no readable verdict.
        self.assertNotIn("was not a list", out, "the report prints the parse's error text, not a cause\n" + out)
        self.assert_unknown_count(out, 2, [(2, "no readable verdict")])
        self.assertFalse([line for line in out.splitlines() if "prose judge" in line and PROSE in line and "UNKNOWN" not in line],
                         "a non-UNKNOWN prose judge line names %s, so the wrong-shape reply was read as a verdict\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    # Each case below is one error that decision_watch.invoke_model returns or raises, read through its real parse and the merge's bucket.
    def test_a_non_json_reply_from_claude_reads_no_readable_verdict(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(claude=replies_with("not json at all"))
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assert_unknown_count(out, 1, [(1, "no readable verdict")])
        self.assertEqual(rc, 0, out)

    def test_an_envelope_with_no_result_text_reads_no_readable_verdict(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(claude=replies_with(json.dumps({"type": "result", "subtype": "success"})))
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assert_unknown_count(out, 1, [(1, "no readable verdict")])
        self.assertEqual(rc, 0, out)

    def test_a_result_text_with_no_json_reads_no_readable_verdict(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge("I cannot give a verdict on this line.")
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assert_unknown_count(out, 1, [(1, "no readable verdict")])
        self.assertEqual(rc, 0, out)

    def test_a_non_zero_claude_exit_reads_model_error(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(claude=replies_with("", returncode=1, stderr="claude: upstream exploded"))
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assertNotIn("upstream exploded", out, "the report prints claude's stderr, not a cause\n" + out)
        self.assert_unknown_count(out, 1, [(1, "model error")])
        self.assertEqual(rc, 0, out)

    def test_a_claude_start_that_raises_reads_model_error(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(claude=raises(OSError("no such file: claude")))
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assertNotIn("no such file", out, "the report prints the start error's text, not a cause\n" + out)
        self.assert_unknown_count(out, 1, [(1, "model error")])
        self.assertEqual(rc, 0, out)

    def test_an_unreadable_token_file_reads_model_error(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        isolated = []

        def unreadable():
            isolated.append(1)
            raise decision_watch.TokenUnreadable()
        claude_calls, rc, out = self.real_judge(isolation=unreadable)
        self.assertEqual(len(isolated), 1, "isolation reads: %d, want 1: the real invoke_model did not reach the token read" % len(isolated))
        self.assertEqual(claude_calls, [], "claude starts: %d, want 0: no model runs when the token cannot be read" % len(claude_calls))
        self.assert_unknown_count(out, 1, [(1, "model error")])
        self.assertEqual(rc, 0, out)

    def test_a_claude_timeout_reads_timed_out(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        claude_calls, rc, out = self.real_judge(claude=raises(subprocess.TimeoutExpired(["claude"], 1)))
        self.assertEqual(len(claude_calls), 1, "claude starts: %d, want 1 for one selected file" % len(claude_calls))
        self.assert_unknown_count(out, 1, [(1, "timed out")])
        self.assertEqual(rc, 0, out)

    def test_a_system_exit_from_the_model_leaves_the_merge_whole(self):
        self.assert_interrupt_leaves_merge_whole("model", SystemExit(3))

    def test_a_keyboard_interrupt_from_the_model_leaves_the_merge_whole(self):
        self.assert_interrupt_leaves_merge_whole("model", KeyboardInterrupt())

    def test_a_system_exit_in_the_plan_leaves_the_merge_whole(self):
        self.assert_interrupt_leaves_merge_whole("plan", SystemExit(3))

    def test_a_keyboard_interrupt_in_the_plan_leaves_the_merge_whole(self):
        self.assert_interrupt_leaves_merge_whole("plan", KeyboardInterrupt())

    def test_the_default_model_stub_is_in_place_in_every_test(self):
        # Without the test base, decision_watch.invoke_model is the real function, and a merge reaching it would start `claude -p`.
        # The first two asserts read identity only, so a red run starts no program.
        self.assertIs(decision_watch.invoke_model, base_model_stub,
                      "decision_watch.invoke_model is not the test base's stub, so a merge could start claude -p")
        self.assertIs(decision_watch._nowindow.run, guarded_run, "decision_watch._nowindow.run is not the claude guard")
        self.assertEqual(decision_watch.invoke_model("probe"), (None, "stubbed by the test base"), "the test base's stub does not read UNKNOWN")

    def test_the_guard_refuses_a_claude_start_and_runs_other_programs(self):
        # Scope first: a program that is not claude runs through the guard. Then the refusal: a claude start never reaches
        # the runner. REAL_RUN is a recorder for that half, so a red run (refusal removed) starts no program.
        ran = decision_watch._nowindow.run([sys.executable, "-c", "print('ran')"], capture_output=True, text=True)
        self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "ran"), "a program that is not claude did not run through the guard")
        started = []

        def recorder(args, **kwargs):
            started.append(list(args))
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        with unittest.mock.patch.dict(guarded_run.__globals__, {"REAL_RUN": recorder}):  # guarded_run reads REAL_RUN from the module that defines it, whichever module holds this class
            with self.assertRaises(ModelStarted):
                decision_watch._nowindow.run(["claude", "-p"])
        self.assertEqual(started, [], "the refused claude start still reached the runner")

    def test_a_renamed_prose_file_has_its_lines_judged_as_added(self):
        # --no-renames in prose_judge_lines: the moved file's lines read as added, so each is judged. Under rename detection a pure
        # rename adds no line, and its lines go unjudged. Scope first: the range is one pure rename of the prose file.
        moved = "docs/notes/moved.md"
        self.setup_range({PROSE: "# Cloud notes\n\nThe cloud runner is idle on weekends.\n"}, {}, renames={PROSE: moved})
        base = sh(self.other, "git", "merge-base", "origin/main", "origin/feat")
        scope = sh(self.other, "git", "diff", "--name-status", "-M", base, "origin/feat")
        self.assertIn("R100\t%s\t%s" % (PROSE, moved), scope, "the range is not a pure rename of %s, so the case proves nothing:\n%s" % (PROSE, scope))
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the moved %s adds its line, so the line is judged\n%s" % (len(stub.prompts), moved, out))
        self.assertIn("idle on weekends", stub.prompts[0], "the call does not carry the moved file's line")

    def test_no_backed_line_and_no_added_prose_makes_no_model_call(self):
        # The range changes code only, and the prose on main cites a file the range does not change.
        self.setup_range({PROSE: "# Cloud notes\n\nCloud sessions cannot push to main (read src/other.py:4).\n"}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "stale"))
        self.assertEqual(stub.prompts, [], "model calls: %d, want 0: no line cites a changed file" % len(stub.prompts))
        self.assertEqual(rc, 0, out)
        self.assertFalse(judge_lines(out, PROSE, "stale"), "the report names %s with no call made" % PROSE)
        self.assertEqual(prose_unknown_lines(out), [], "the merge made no call, yet printed an UNKNOWN line")

    def test_a_line_the_range_adds_to_governed_prose_is_judged_with_no_backing_change(self):
        # No backing file changes and the line has no cite, so only the diff base can select it: main holds the old line,
        # and feat adds line 5. The old line on main is in no added line, so the call must not carry it.
        old = "# Cloud notes\n\nAn old line on main.\n"
        self.setup_range({PROSE: old}, {}, later={PROSE: old + "\nCloud sessions run in a container.\n"})
        # Control: the line names no source at all, so the tool leaves nothing out. Its why says a file was skipped for size, which the tool
        # never reads: the line reads unbacked.
        stub, rc, out = self.judge(verdict_for(5, "unbacked", "merge/merge.py was skipped for size"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the range adds one prose line with no cite" % len(stub.prompts))
        self.assertIn(PROSE, stub.prompts[0], "the call does not name %s" % PROSE)
        self.assertIn("Line 5: Cloud sessions run in a container.", stub.prompts[0], "the call does not carry the line the range adds, at line 5")
        self.assertNotIn("An old line on main", stub.prompts[0], "the call carries a line that main holds, not one the range adds")
        self.assertEqual(judged_row(out, PROSE, 5), ["merge: #7 prose judge, %s:5 unbacked: merge/merge.py was skipped for size" % PROSE],
                         "the report does not name %s:5 as unbacked\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    def test_an_unreadable_base_reads_unknown_and_never_holds_the_merge(self):
        # The base's rev-parse fails in confirm, and only that call fails: the merge's other git reads run. The report names the
        # unreadable base, and the merge still lands with rc 0.
        old = "# Cloud notes\n\nAn old line on main.\n"
        self.setup_range({PROSE: old}, {}, later={PROSE: old + "\nCloud sessions run in a container.\n"})
        real_git, reached = merge.git, []

        def base_unreadable(cwd, *a, **kw):
            if sys._getframe(1).f_code.co_name == "confirm" and a == ("rev-parse", "--verify", "-q", "origin/main^{commit}"):
                reached.append(a)
                return 1, ""
            return real_git(cwd, *a, **kw)
        with unittest.mock.patch.object(merge, "git", base_unreadable):
            rc, out = self.run_capped()
        self.assertEqual(len(reached), 1, "the base's rev-parse was reached %d times, want 1: the case did not hit its seam" % len(reached))
        self.assertIn("prose judge UNKNOWN: the base could not be read", out, "the report names no unreadable base\n" + out)
        self.assertEqual(prose_unknown_lines(out), ["merge: #7 prose judge UNKNOWN: the base could not be read, so no line was judged."],
                         "a plan-level failure is the only UNKNOWN line, so no other UNKNOWN line may print beside it\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land after the base could not be read")

    def test_a_base_read_that_times_out_still_lands_the_merge(self):
        # The base read in confirm raises TimeoutExpired, and only that read: the merge's other steps run. The try around the read
        # holds the merge: ff_main, afterMerge and the branch cut all run, the report names the unreadable base, and rc is 0.
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["echo ran > after.txt"]))
        put_base_config(self, json.dumps(cfg))
        old = "# Cloud notes\n\nAn old line on main.\n"
        self.setup_range({PROSE: old}, {}, later={PROSE: old + "\nCloud sessions run in a container.\n"})
        before = self.head("main")
        real_git, reached = merge.git, []

        def base_times_out(cwd, *a, **kw):
            if sys._getframe(1).f_code.co_name == "confirm" and a == ("rev-parse", "--verify", "-q", "origin/main^{commit}"):
                reached.append(a)
                raise subprocess.TimeoutExpired(cmd=list(a), timeout=1)
            return real_git(cwd, *a, **kw)
        out, err = io.StringIO(), io.StringIO()
        self.assertTrue(hasattr(merge, "_pj"), PJ_UNBOUND)
        with unittest.mock.patch.object(merge, "git", base_times_out), unittest.mock.patch.object(merge._pj, CAP_NAME, PROSE_CAP):
            try:
                rc, _ = self.run_merge("7", "--confirm", stdout=out, stderr=err)
            except subprocess.TimeoutExpired:  # a read that escapes confirm: the asserts below read the state it left
                rc = None
        text = out.getvalue() + err.getvalue()
        self.assertEqual(len(reached), 1, "the base read was reached %d times, want 1: the case did not hit its seam\n%s" % (len(reached), text))
        self.assertNotEqual(self.head("main"), before, "origin main did not move: the merge did not land after the base read timed out\n" + text)
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), self.head("main"), "local main did not move to the merge commit: ff_main did not run\n" + text)
        self.assertTrue(os.path.exists(os.path.join(self.co, "after.txt")), "afterMerge did not run after the base read timed out\n" + text)
        self.assertNotIn("refs/heads/feat", self.refs(), "origin feat is still there: the branch was not cut after the base read timed out\n" + text)
        self.assertIn("prose judge UNKNOWN: the base could not be read", text, "the report names no unreadable base\n" + text)
        self.assertEqual(rc, 0, text)

    def test_the_model_call_runs_after_the_merge_lock_is_released(self):
        # confirm holds the lock from acquire until the release in its finally. A model call waits up to MODEL_TIMEOUT, so it
        # must come after that release. Building the prompt under the lock is allowed.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        events = []
        lock = OrderLock(self.co, now=lambda: self.now, pause=lambda s: None)
        lock.events = events
        answer = verdict_for(3, "holds")

        def timed(prompt):
            events.append("invoke")
            return answer(prompt)
        with unittest.mock.patch.object(decision_watch, "invoke_model", JudgeStub(timed)):
            rc, out = self.run_merge("7", "--confirm", lock=lock)
        self.assertIn("invoke", events, "the model was never called, so the order is unknown: events %s" % events)
        self.assertIn("release", events[:events.index("invoke")], "the model call ran with the merge lock held: events %s" % events)

    def test_a_timeout_on_a_long_doc_collapses_to_one_count_line(self):
        # Packed: 400 long lines are more than three calls hold. The calls time out, so the lines they hold read timed out, and the lines
        # past the three calls are one count. All of it is one UNKNOWN count line. UNKNOWNs take no finding slot.
        self.setup_range({PROSE: tagged_doc(["cap-l%03d" % n for n in range(1, 401)])}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(timed_out, cap=None)
        self.assertEqual(len(stub.prompts), merge.PROSE_JUDGE_MAX_CALLS, "model calls: %d, want the cap of %d (%s)" % (len(stub.prompts), merge.PROSE_JUDGE_MAX_CALLS, PACK_PICK))
        timed = len([t for prompt in stub.prompts for t in tags_in(prompt)])
        self.assert_unknown_count(out, 400, [(timed, "timed out"), (400 - timed, "past the call cap")])
        self.assertNotIn("more lines not shown", out, "a count of lines past a cap, but UNKNOWNs never take the finding cap\n" + out)
        self.assertEqual(rc, 0, out)

    def test_the_line_cap_is_the_named_constant_twenty(self):
        self.assertEqual(getattr(merge, "PROSE_JUDGE_MAX_LINES", None), 20, "merge.PROSE_JUDGE_MAX_LINES is not the named cap of 20 judge lines")

    def test_a_21_line_timeout_collapses_to_one_count_line_of_21(self):
        # 21 timed-out lines pass the finding cap of 20 and are still one UNKNOWN line: UNKNOWNs never take the cap.
        self.setup_range({PROSE: cited_lines(21)}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(timed_out)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 21, [(21, "timed out")])
        self.assertNotIn("more lines not shown", out, "a count of 1 line past the cap of 20: the UNKNOWN lines took the cap\n" + out)

    def malformed_reply(self, bad):
        """The merge with `bad` as every call's reply, over PROSE (two cited lines) and OTHER_PROSE (one). -> (calls, rc, out)."""
        self.setup_range({PROSE: TWO_CITE_DOC, OTHER_PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub = JudgeStub(lambda prompt: (bad, None))
        with unittest.mock.patch.object(decision_watch, "invoke_model", stub):
            rc, out = self.run_capped(cap=None)
        return len(stub.prompts), rc, out

    def assert_malformed_reads_unknown(self, bad):
        # Re-pointed by the packing pick (PACK_PICK): the three selected lines of both files share one call, so a reply the merge cannot read is
        # UNKNOWN for every line in that call, and no verdict prints for either file.
        calls, rc, out = self.malformed_reply(bad)
        self.assertEqual(calls, 1, "model calls: %d for two files, want 1: the files share one call (%s)" % (calls, PACK_PICK))
        self.assert_unknown_count(out, 3, [(3, "no readable verdict")])
        self.assertFalse([line for line in out.splitlines() if "prose judge" in line and "UNKNOWN" not in line and not line.startswith(TOTAL_PREFIX)],
                         "a verdict printed from a malformed reply\n" + out)
        self.assert_total(out, stale=0, unbacked=0, unknown=0, not_judged=3)  # the three unjudged lines count in the total
        self.assertEqual(rc, 0, out)

    def test_a_reply_whose_verdicts_are_not_a_list_reads_unknown(self):
        self.assert_malformed_reads_unknown({"verdicts": "stale"})

    def test_a_reply_with_a_string_line_reads_unknown(self):
        self.assert_malformed_reads_unknown({"verdicts": [{"line": "3", "verdict": "stale", "why": "w"}, {"line": 5, "verdict": "stale", "why": "w"}]})

    def test_a_reply_with_a_float_line_reads_unknown(self):
        self.assert_malformed_reads_unknown({"verdicts": [{"line": 3.0, "verdict": "stale", "why": "w"}, {"line": 5, "verdict": "stale", "why": "w"}]})

    def test_a_reply_with_a_verdict_outside_the_three_reads_unknown(self):
        self.assert_malformed_reads_unknown({"verdicts": [{"line": 3, "verdict": "maybe", "why": "w"}, {"line": 5, "verdict": "stale", "why": "w"}]})

    def test_a_symlinked_backing_file_is_not_read_into_the_prompt(self):
        # A backing path that is a symlink names a file outside the repo, so its text never goes into the prompt.
        marker = "OUTSIDE-MARKER-4c1e"
        outside = os.path.join(self.t, "outside.txt")
        put(outside, "".join("%s line %d\n" % (marker, n) for n in range(1, 8)))  # long enough that the cited line 4 exists
        self.skip_unless_symlinks(outside)
        self.setup_range({PROSE: CITE_DOC}, {}, links={BACKING: outside})
        stub, rc, out = self.judge(verdict_for(3, "unbacked", "no cited file backs the line"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the line cites the changed %s" % (len(stub.prompts), BACKING))
        self.assertIn("cited text of %s" % BACKING, stub.prompts[0], "scope: the prompt has no cited-text section for %s" % BACKING)
        self.assertNotIn(marker, stub.prompts[0], "the prompt carries text read through the symlink %s to a file outside the repo" % BACKING)
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unknown: the cited file %s cannot be read" % (PROSE, BACKING)],
                         "the unbacked line over the symlinked %s does not read unknown with the reason the tool recorded\n%s" % (BACKING, out))

    def test_a_symlink_checked_out_as_a_plain_file_reads_unknown(self):
        # Windows with core.symlinks off: git writes a tracked symlink (index mode 120000) as a plain file that holds the target path. The disk
        # alone reads that as a file, so read_backing asks the index too: the cited line reads unknown, and the target path is never judged as text.
        outside = os.path.join(self.t, "outside.txt")
        self.skip_unless_symlinks(outside)
        self.setup_range({PROSE: CITE_DOC}, {}, links={BACKING: outside})
        self.assertTrue(sh(self.other, "git", "ls-files", "-s", "--", BACKING).startswith("120000 "),
                        "the fixture did not commit %s as a symlink (index mode 120000)" % BACKING)
        sh(self.co, "git", "config", "core.symlinks", "false")  # the merge's worktree is checked out from this clone, so its checkout writes the link as a plain file
        stub, rc, out = self.judge(verdict_for(3, "unbacked", "no cited file backs the line"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the line cites the changed %s" % (len(stub.prompts), BACKING))
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unknown: the cited file %s cannot be read" % (PROSE, BACKING)],
                         "the line that cites a tracked symlink checked out as a plain file is judged, not read unknown\n" + out)

    def test_a_cite_to_a_file_this_change_deletes_stays_unbacked(self):
        # The change deletes docs/decisions/first.md, which main keeps, and this line cites it: a dead cite, not a source the prompt left out. Its
        # unbacked verdict stays unbacked, where the symlinked file above, which is there but unread, reads unknown.
        deleted = "docs/decisions/first.md"
        self.setup_range({PROSE: "# Cloud notes\n\nCloud sessions cannot push to main (read %s:3).\n" % deleted}, {BACKING: BACKING_TEXT}, removes=(deleted,))
        stub, rc, out = self.judge(verdict_for(3, "unbacked", "no cited file backs the line"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the line cites the file this change deletes" % len(stub.prompts))
        self.assertIn("cited text of %s" % deleted, stub.prompts[0], "scope: the prompt has no cited-text section for the deleted file")
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unbacked: no cited file backs the line" % PROSE],
                         "the unbacked line that cites a deleted file does not stay unbacked\n" + out)
        self.assertEqual(prose_unknown_lines(out), [], "a dead cite added an UNKNOWN line\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_control_character_in_the_prose_line_is_not_sent(self):
        prose = "# Cloud notes\n\nCloud sessions\x1b[31m cannot push to main (read src/widget.py:4).\n"
        self.setup_range({PROSE: prose}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertIn("cannot push to main", stub.prompts[0], "scope: the prompt does not carry the prose line")
        self.assertEqual(controls(stub.prompts[0]), [], "the prompt carries control characters from the prose line: %r" % controls(stub.prompts[0]))

    def test_a_control_character_in_the_cited_text_is_not_sent(self):
        cited = "a = 1\nb = 2\nc = 3\nd\t=\t4\x07\n"  # the tabs are the control: they survive, and only the bell goes
        self.setup_range({PROSE: CITE_DOC}, {BACKING: cited})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertIn("d\t=\t4", stub.prompts[0], "scope: the prompt does not carry the cited line")
        self.assertEqual(controls(stub.prompts[0]), [], "the prompt carries control characters from the cited text: %r" % controls(stub.prompts[0]))

    def test_a_control_character_in_why_is_not_reported(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "stale", "the cited file says \x1b[31motherwise\x07"))
        lines = judge_lines(out, "%s:3" % PROSE, "stale")
        self.assertTrue(lines, "scope: no stale line at %s:3" % PROSE)
        self.assertEqual(controls("\n".join(lines)), [], "the report carries control characters from why: %r" % controls("\n".join(lines)))

    def test_the_default_cap_is_three_model_calls(self):
        # Pins the default cap on judge model calls per merge, so a change to the default fails here. The test reads the real default, not a patched one.
        self.assertEqual(merge.PROSE_JUDGE_MAX_CALLS, 3, "the default cap on model calls per merge is not 3")

    def test_the_default_cap_sends_three_files_and_reads_the_fourth_unknown(self):
        # Re-pointed by the packing pick (PACK_PICK): four files of 100 cited lines under the default cap make three calls, one holds lines
        # of two files, and every line the three calls do not hold is counted on the past-cap line. A fourth file's lines cannot go unjudged
        # in silence: the count must match them exactly. The test reads the real default, not a patched one.
        names = ("docs/notes/a.md", "docs/notes/b.md", "docs/notes/c.md", "docs/notes/d.md")
        self.setup_range({p: tagged_doc(["%s-l%03d" % (x, n) for n in range(1, 101)]) for p, x in zip(names, "abcd")}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertEqual(len(stub.prompts), 3, "model calls: %d for 4 selected files, want the default cap of 3 (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertTrue(any(len({p for p, _ in judged_pairs(prompt)}) > 1 for prompt in stub.prompts),
                        "no call holds lines of two files: the calls are per file (%s)" % PACK_PICK)
        unjudged = 400 - len([t for prompt in stub.prompts for t in tags_in(prompt)])
        self.assertGreater(unjudged, 0, "every line went into the calls, so none is counted past the cap")
        self.assert_unknown_count(out, unjudged, [(unjudged, "past the call cap")])
        self.assertEqual(rc, 0, out)

    def test_a_selected_line_the_model_skips_reads_unknown(self):
        # Confirm reads a selected line that gets no verdict as UNKNOWN, so no skipped line passes silently. The held line still prints nothing.
        self.setup_range({PROSE: TWO_CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, "skipped by the reply")])
        self.assertFalse([line for line in out.splitlines() if "%s:3" % PROSE in line], "the report names %s:3, which the reply held" % PROSE)
        self.assertEqual(rc, 0, out)

    def test_five_prose_files_collapse_their_unknowns_into_one_count_line(self):
        # Re-pointed by the packing pick (PACK_PICK): UNKNOWNs collapse to one count line with their causes, and findings print in full.
        # The five small files (12 lines) share the first call with the head of a 300-line file. The two calls after it hold the rest of
        # the big file and time out, and the lines past the three calls are one count. One line of LANE_A is left out of the reply.
        big = "docs/notes/z-big.md"
        small = {LANE_A: THREE_CITE_DOC, LANE_B: THREE_CITE_DOC, LANE_C: TWO_CITE_DOC, LANE_D: TWO_CITE_DOC, LANE_E: TWO_CITE_DOC}
        self.setup_range({"docs/notes/base.md": PLAIN_DOC},
                         {**small, big: tagged_doc(["big-l%03d" % n for n in range(1, 301)]), BACKING: BACKING_TEXT})
        verdicts = {(LANE_A, 3): ("unbacked", "no cited file backs it"), (LANE_A, 5): ("stale", "the cited file says otherwise")}

        def reply(path, number):
            if (path, number) == (LANE_A, 7):
                return None
            return verdicts.get((path, number), ("holds", "the cited file agrees"))

        def small_call_or_timeout(prompt):
            if any(path in small for path, _ in judged_pairs(prompt)):
                return answering(reply)(prompt)
            return timed_out(prompt)
        stub, rc, out = self.judge(small_call_or_timeout, cap=None)
        self.assertEqual(len(stub.prompts), 3, "model calls: %d, want 3: the default cap (%s)" % (len(stub.prompts), PACK_PICK))
        groups = [judged_pairs(prompt) for prompt in stub.prompts]
        small_groups = [g for g in groups if any(path in small for path, _ in g)]
        self.assertEqual(len(small_groups), 1, "calls holding the five small files: %d, want 1: they pack into one call (%s)" % (len(small_groups), PACK_PICK))
        self.assertTrue(set(small) <= {path for path, _ in small_groups[0]}, "the first call does not hold all five small files (%s)" % PACK_PICK)
        timed = sum(len(g) for g in groups if not any(path in small for path, _ in g))
        past = 12 + 300 - sum(len(g) for g in groups)
        lines = out.splitlines()
        findings = ["merge: #7 prose judge, %s:3 unbacked: no cited file backs it" % LANE_A,
                    "merge: #7 prose judge, %s:5 stale: the cited file says otherwise" % LANE_A]
        for finding in findings:
            self.assertIn(finding, lines, "the finding is not printed in full: %r\n%s" % (finding, out))
        self.assert_unknown_count(out, timed + past + 1, [(timed, "timed out"), (past, "past the call cap"), (1, "skipped by the reply")])
        self.assert_total(out, stale=1, unbacked=1, unknown=0, not_judged=timed + past + 1)  # the total counts the unjudged lines too: N is the UNKNOWN count
        self.assertLess(max(lines.index(f) for f in findings), lines.index(prose_unknown_lines(out)[0]), "a finding prints after the UNKNOWN line\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land")

    def test_21_findings_print_20_and_a_count_of_one_then_the_unknown_line(self):
        # Re-pointed by the packing pick (PACK_PICK): UNKNOWNs do not take the finding cap. 21 stale lines of LANE_A and one line of LANE_B
        # share one call; LANE_B's line is left out of the reply, so it reads skipped. 21 findings print 20 and one count line, then the UNKNOWN line.
        self.setup_range({"docs/notes/base.md": PLAIN_DOC}, {LANE_A: cited_lines(21), LANE_B: CITE_DOC, BACKING: BACKING_TEXT})
        answer = answering(lambda path, number: ("stale", "the cited file says otherwise") if path == LANE_A else None)
        stub, rc, out = self.judge(answer, cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two files pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        lines = out.splitlines()
        findings = [line for line in lines if line.startswith("merge: #7 prose judge, %s:" % LANE_A)]
        self.assertEqual(len(findings), 20, "finding lines: %d, want 20: the finding cap\n%s" % (len(findings), out))
        counts = [line for line in lines if re.match(r"^merge: #7 prose judge: \d+ more lines not shown$", line)]
        self.assertEqual(counts, ["merge: #7 prose judge: 1 more lines not shown"], "the count line for the findings past the cap is not 1\n" + out)
        self.assert_unknown_count(out, 1, [(1, "skipped by the reply")])
        unknown = prose_unknown_lines(out)[0]
        self.assertLess(lines.index(findings[-1]), lines.index(counts[0]), "the count line does not follow the last finding\n" + out)
        self.assertLess(lines.index(counts[0]), lines.index(unknown), "the count line does not come before the UNKNOWN line\n" + out)
        self.assert_total(out, stale=21, unbacked=0, unknown=0, not_judged=1)  # the 21 stale lines all count, the 20 printed and the one past the cap; the skipped line is not judged
        self.assertEqual(rc, 0, out)

    def test_past_the_cap_the_unknown_row_drops_and_the_unbacked_row_stays(self):
        # The cap drops an unknown row before an unbacked one. LANE_A's line names hooks/x.py, which is over 256 KB, so the tool leaves that file
        # out, and the line's unbacked verdict reads unknown. LANE_A sorts first. LANE_C's line cites the shown src/widget.py, so its unbacked
        # verdict stays unbacked, and LANE_C sorts last. The 19 stale lines of LANE_B fill 19 of the 20 finding slots: 21 rows, one over the cap.
        same = "The runner is `%s` `run_all` and returns 3.\n" % NAMED
        self.setup_range({"docs/notes/base.md": PLAIN_DOC},
                         {LANE_A: "# Named notes\n\n" + same, LANE_B: cited_lines(19), LANE_C: CITE_DOC, BACKING: BACKING_TEXT,
                          NAMED: "run_all " + "y" * (256 * 1024)})

        def reply(path, number):
            if path == LANE_B:
                return ("stale", "the cited file says otherwise")
            return ("unbacked", "no cited file backs it")
        stub, rc, out = self.judge(answering(reply), cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the three files pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertIn("named path: %s skipped for size" % NAMED, stub.prompts[0], "scope: the prompt does not say %s was skipped for size" % NAMED)
        lines = out.splitlines()
        stale = [line for line in lines if line.startswith("merge: #7 prose judge, %s:" % LANE_B)]
        self.assertEqual(len(stale), 19, "stale finding lines: %d, want all 19: a row past the cap took a slot ahead of a stale line\n%s" % (len(stale), out))
        self.assertEqual(judged_row(out, LANE_C, 3), ["merge: #7 prose judge, %s:3 unbacked: no cited file backs it" % LANE_C],
                         "the unbacked row is cut, so the cap did not drop the unknown row first, or the row reads some other way\n" + out)
        self.assertEqual(judged_row(out, LANE_A, 3), [], "the unknown row is printed beside an unbacked row the cap should keep\n" + out)
        counts = [line for line in lines if re.match(r"^merge: #7 prose judge: \d+ more lines not shown$", line)]
        self.assertEqual(counts, ["merge: #7 prose judge: 1 more lines not shown"], "the cap does not cut exactly one row\n" + out)
        self.assert_total(out, stale=19, unbacked=1, unknown=1, not_judged=0)  # the cut unknown row still counts
        self.assertEqual(rc, 0, out)

    def test_a_line_not_judged_never_takes_a_finding_slot(self):
        # Re-pointed by the packing pick (PACK_PICK): 20 stale lines of LANE_A and one line of LANE_B share one call, and LANE_B's line is left
        # out of the reply. All 20 findings print, no count line for findings appears, and the UNKNOWN line prints.
        self.setup_range({"docs/notes/base.md": PLAIN_DOC}, {LANE_A: cited_lines(20), LANE_B: CITE_DOC, BACKING: BACKING_TEXT})
        answer = answering(lambda path, number: ("stale", "the cited file says otherwise") if path == LANE_A else None)
        stub, rc, out = self.judge(answer, cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two files pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        findings = [line for line in out.splitlines() if line.startswith("merge: #7 prose judge, %s:" % LANE_A)]
        self.assertEqual(len(findings), 20, "finding lines: %d, want all 20: the UNKNOWN line took a finding slot\n%s" % (len(findings), out))
        self.assertNotIn("more lines not shown", out, "a count line for findings that all fit: the UNKNOWN line took a slot\n" + out)
        self.assert_unknown_count(out, 1, [(1, "skipped by the reply")])
        self.assertEqual(rc, 0, out)

    def test_the_unknown_line_names_a_cause_never_the_raw_error_text(self):
        # invoke_model's error text is never printed: the line names the bucket, model error, and the text stays out.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(lambda prompt: (None, "RAW-ERROR-7f3a: /home/user/secret/stderr"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertNotIn("RAW-ERROR-7f3a", out, "the report prints the raw error text, not a cause\n" + out)
        self.assert_unknown_count(out, 1, [(1, "model error")])
        self.assertEqual(rc, 0, out)

    def test_a_call_with_no_verdict_and_no_error_reads_no_readable_verdict(self):
        # The ruling of 03:20 CST: a None verdict with no error has no readable verdict, so it is not a model error.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(lambda prompt: (None, None))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, "no readable verdict")])
        self.assertEqual(rc, 0, out)

    def test_a_merge_with_every_line_judged_prints_no_unknown_line(self):
        # The empty state, re-pointed by the packing pick (PACK_PICK): each selected line gets a verdict, so no UNKNOWN line prints and the
        # stale finding prints in full. The two files share one call.
        self.setup_range({"docs/notes/base.md": PLAIN_DOC}, {LANE_A: CITE_DOC, LANE_B: CITE_DOC, BACKING: BACKING_TEXT})
        answer = answering(lambda path, number: ("stale", "the cited file says otherwise") if path == LANE_A else ("holds", "the cited file agrees"))
        stub, rc, out = self.judge(answer, cap=None)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the two files pack into one call (%s)" % (len(stub.prompts), PACK_PICK))
        self.assertIn("merge: #7 prose judge, %s:3 stale: the cited file says otherwise" % LANE_A, out.splitlines(),
                      "the stale finding is not printed in full\n" + out)
        self.assertEqual(prose_unknown_lines(out), [], "every line was judged, yet an UNKNOWN line printed\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_selection_that_raises_is_the_only_unknown_line(self):
        # A plan-level failure: the selection raises before any call, so one UNKNOWN line stands for the merge and no count line follows.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub = JudgeStub(verdict_for(3, "holds"))
        self.assertTrue(hasattr(merge, "_pj"), PJ_UNBOUND)
        with unittest.mock.patch.object(merge._pj, "prose_judge_lines", side_effect=RuntimeError("selection broke")), \
                unittest.mock.patch.object(decision_watch, "invoke_model", stub):
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(stub.prompts, [], "model calls: %d, want 0: the selection failed before any call" % len(stub.prompts))
        unknown = prose_unknown_lines(out)
        self.assertEqual(len(unknown), 1, "UNKNOWN lines: %d, want 1: the selection failure is the only one\n%s" % (len(unknown), out))
        self.assertIn("could not run", unknown[0], "the UNKNOWN line does not name a run that could not run: %r" % unknown[0])
        self.assertNotIn("lines not judged", out, "a count line printed beside a plan-level failure\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_named_path_line_with_no_cite_sends_its_excerpt_in_one_call(self):
        # The line is added by the range and cites nothing. It names hooks/x.py and run_all in backticks, so the one call carries
        # the lines of hooks/x.py around run_all, read at head.
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, {PROSE: NAMED_DOC, NAMED: numbered_source("xs", 30, named={12})})
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertIn("Line 3: The runner is `%s` `run_all`" % NAMED, stub.prompts[0], "scope: the call does not carry the named line")
        got = tokens(stub.prompts[0], "xs")
        self.assertEqual(got, ["xs%03d" % n for n in range(9, 16)],
                         "the call carries the lines %s of %s, want lines 9 to 15 around run_all" % (got, NAMED))

    def test_three_named_paths_make_one_call_under_twelve_kilobytes(self):
        # The cost pin: one prose file is one model call, and three named paths keep its prompt under 12 KB. Each file has 2000-character
        # rows and names run_all on one line, so the excerpt is one 7-row window per path. Each file is 200 KB, under the 256 KB size skip.
        # Full-length rows make the bound depend on the per-row cut: uncut, the three windows alone are about 42 KB.
        files = {"hooks/a.py": "pa", "hooks/b.py": "pb", "hooks/c.py": "pc"}
        feat = {PROSE: THREE_NAMED_DOC}
        for path, tag in files.items():
            feat[path] = numbered_source(tag, 100, named={50}, width=2000)
        self.setup_range({SIDE_PROSE: PLAIN_DOC}, feat)
        holds = answering(lambda path, number: ("holds", "w") if number in (3, 5, 7) else None)
        stub, rc, out = self.judge(holds)
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: one prose file is one call" % len(stub.prompts))
        prompt = stub.prompts[0]
        for path, tag in files.items():
            got = tokens(prompt, tag)
            self.assertGreater(len(got), 0, "the call carries no lines of %s" % path)
            self.assertLessEqual(len(got), 40, "the call carries %d lines of %s, want at most 40" % (len(got), path))
        size = len(prompt.encode("utf-8"))
        self.assertLess(size, 12 * 1024, "the prompt is %d bytes for three named paths, want under 12 KB" % size)

    # The where-else judge (merge.py prose_judge_plan, prose_judge_run, prose_judge_prompt). A merge that lands a ruling asks the model
    # where else the same mistake class applies. The fixture ruling is the claim-at-merge rule; its other number-minting place is a guard
    # section file (hooks/test_guard.py load_sections). The stub answers the where-else prompt, the one that names SECTION_PATH, and holds
    # every prose line, so the prose judge's own call never reads as the where-else call.
    def changed_paths(self):
        """The paths the PR changes against main: the range's own diff, read after setup_range has taken main's base."""
        sh(self.other, "git", "fetch", "-q", "origin")
        return set(sh(self.other, "git", "diff", "--name-only", "origin/main...origin/feat").split())

    def setup_landing(self, main_files, feat_files, later=None, renames=None):
        """setup_range for a PR that lands something, then the records page the generator writes for the head, committed on the head when the
        page changed. The merge's records check rebuilds the page on the merged tree and stops the merge when the head's page would change.
        `later` is setup_range's one more feat commit, after main's base is taken: a change to a file main already has."""
        self.setup_range(main_files, feat_files, later=later, renames=renames)
        o = self.other
        sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        sh(o, "git", "add", "-A")
        if sh(o, "git", "status", "--porcelain"):
            sh(o, "git", "commit", "-qm", "feat: the records page the generator writes for this head")
        sh(o, "git", "push", "-q", "origin", "feat")

    def setup_ruling(self, main_files):
        self.setup_landing(main_files, {RULING_PATH: RULING_DOC})

    def setup_record_edit(self, appended):
        """The PR edits the existing decision record: `appended` lines go on its end, and nothing else in it changes."""
        added = "".join("A line the edit adds, %d.\n" % i for i in range(appended))
        self.setup_landing(SECTIONS, {"docs/decisions/first.md": record("D-001", "first") + added})

    def judge_where_else(self, answer):
        """The merge with a where-else stub: a where-else call that does not ask in the PLACES shape gets no answer. -> (stub, rc, out)."""
        return self.judge(answer, stub_class=WhereElseStub)

    def where_else_limit(self, name):
        """A named limit of the where-else judge, read from merge.py by name. A name it does not define fails the case as an assert."""
        value = getattr(merge, name, None)
        self.assertIsNotNone(value, "merge.%s is not defined: the where-else judge has no %s" % (name, name))
        return value

    def assert_where_else_unknown(self, answer, cause):
        """One where-else UNKNOWN line naming `cause`, no candidate line, and the merge landed with exit status 0: the judge is report-only."""
        self.setup_ruling(SECTIONS)
        before = self.head("main")
        stub, rc, out = self.judge_where_else(route(answer))
        lines = where_else_unknown_lines(out)
        self.assertEqual(len(lines), 1, "where-else UNKNOWN lines: %d, want 1: one count line for the one call\n%s" % (len(lines), out))
        self.assertIn(cause, lines[0], "the where-else UNKNOWN line does not name the cause %r: %r" % (cause, lines[0]))
        self.assertEqual(where_else_candidates(out), [], "a failed call printed a candidate line\n" + out)
        self.assertEqual(rc, 0, "the where-else failure changed the exit status to %s: the judge is report-only\n%s" % (rc, out))
        self.assertNotEqual(self.head("main"), before, "origin main did not move: the merge did not land\n" + out)

    def test_a_ruling_pr_sends_the_ruling_and_the_section_files_in_one_where_else_call(self):
        self.setup_ruling(SECTIONS)
        self.assertEqual(self.changed_paths(), {RULING_PATH, merge.RECORDS_PAGE},
                         "scope: the PR must land the ruling and its records page, and nothing else")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = [p for p in stub.prompts if SECTION_PATH in p]
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: one ruling PR makes one call\n%s" % (len(where), out))
        self.assertIn("Claim the number at merge.", where[0], "the where-else prompt does not carry the ruling text")
        self.assertIn("# section 442", where[0], "the where-else prompt does not carry the section file's first line, so the model cannot name its number")
        self.assertRegex(where[0], r"(?i)other repo|another repo|cross-repo|other repositories",
                         "the where-else prompt does not say that other repos are unread")

    def test_a_where_else_reply_naming_a_section_prints_one_candidate_line(self):
        self.setup_ruling(SECTIONS)
        stub, rc, out = self.judge_where_else(route(lambda prompt: (WHERE_ELSE_REPLY, None)))
        candidates = where_else_candidates(out)
        self.assertEqual(len(candidates), 1, "candidate lines: %d, want 1: one reply that names one place\n%s" % (len(candidates), out))
        self.assertIn("section 442", candidates[0], "the candidate line does not name section 442: %r" % candidates[0])
        self.assertIn("vary", candidates[0], "the candidate line does not say that model verdicts vary run to run: %r" % candidates[0])
        self.assertEqual(rc, 0, "the candidate line changed the exit status to %s: the judge is report-only\n%s" % (rc, out))

    def test_a_pr_that_lands_no_ruling_makes_no_model_call(self):
        self.setup_range(SECTIONS, {BACKING: BACKING_TEXT})
        self.assertEqual(self.changed_paths(), {BACKING}, "scope: the PR must land no ruling, rule or guard")
        stub, rc, out = self.judge_where_else(route(lambda prompt: (WHERE_ELSE_REPLY, None)))
        self.assertEqual(stub.prompts, [], "model calls: %d, want 0: no ruling landed\n%s" % (len(stub.prompts), out))
        self.assertEqual(where_else_candidates(out), [], "a PR with no ruling printed a candidate line\n" + out)

    def test_a_where_else_model_error_prints_one_unknown_line_and_the_merge_lands(self):
        self.assert_where_else_unknown(raises(RuntimeError("model exited 1")), CAUSE_MODEL_ERROR)

    def test_a_where_else_timeout_prints_one_unknown_line_and_the_merge_lands(self):
        self.assert_where_else_unknown(lambda prompt: (None, decision_watch.MODEL_TIMEOUT_ERROR), CAUSE_TIMED_OUT)

    def test_a_where_else_reply_with_no_verdict_text_prints_one_unknown_line_and_the_merge_lands(self):
        self.assert_where_else_unknown(
            lambda prompt: (None, decision_watch.REPLY_RESULT_ERROR + " carried no JSON verdict: a stray reply"), CAUSE_NO_VERDICT)

    def test_a_where_else_reply_of_the_wrong_shape_prints_one_unknown_line_and_the_merge_lands(self):
        self.assert_where_else_unknown(lambda prompt: ({"places": "several"}, None), CAUSE_NO_VERDICT)

    def test_a_tree_with_sixty_section_files_names_every_one_in_the_where_else_prompt(self):
        sections = {**SECTIONS, **{"tests/guard/s%05d-case-%d.py" % (n, n): "# section %d\n" % n for n in range(1, 60)}}
        self.setup_ruling(sections)
        stub, rc, out = self.judge_where_else(route(no_places))
        where = [p for p in stub.prompts if SECTION_PATH in p]
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1 for sixty section files\n%s" % (len(where), out))
        missing = [path for path in sections if path not in where[0]]
        self.assertEqual(missing, [], "the where-else prompt leaves out %d of %d section files" % (len(missing), len(sections)))

    def assert_where_else_seam_unknown(self, fault, reached, text):
        """The merge with merge.git replaced by `fault` at one read: one where-else UNKNOWN line that says `text`, no model call, the merge lands."""
        before = self.head("main")
        stub = WhereElseStub(route(no_places))
        with unittest.mock.patch.object(merge, "git", fault), unittest.mock.patch.object(decision_watch, "invoke_model", stub):
            rc, out = self.run_capped()
        self.assertEqual(len(reached), 1, "the seam was reached %d times, want 1: the case did not hit its seam" % len(reached))
        self.assertEqual(where_else_calls(stub), [], "a where-else call was made without what it needs\n" + out)
        lines = where_else_unknown_lines(out)
        self.assertEqual(len(lines), 1, "where-else UNKNOWN lines: %d, want 1\n%s" % (len(lines), out))
        self.assertIn(text, lines[0], "the where-else UNKNOWN line does not say %r: %r" % (text, lines[0]))
        self.assertEqual(rc, 0, "the unreadable read changed the exit status to %s\n%s" % (rc, out))
        self.assertNotEqual(self.head("main"), before, "origin main did not move: the merge did not land\n" + out)

    def test_the_where_else_call_asks_in_the_places_shape(self):
        self.setup_ruling(SECTIONS)
        stub, rc, out = self.judge_where_else(route(no_places))
        self.assertEqual(len(where_else_calls(stub)), 1, "where-else calls: %d, want 1\n%s" % (len(where_else_calls(stub)), out))
        self.assertEqual(where_else_shapes(stub), [decision_watch.PLACES],
                         "the where-else call asked in another shape, and a reply in that shape is no answer\n" + out)

    def test_a_reply_past_the_places_cap_prints_the_cap_and_a_count_line(self):
        cap = self.where_else_limit("WHERE_ELSE_MAX_PLACES")
        self.assertEqual(cap, 10, "the places cap is ten, the value the decision record gives")  # pinned: a read by name alone would follow a changed cap
        places = [{"path": "hooks/place-%02d.py" % i, "section": None, "why": "the same mistake"} for i in range(12)]
        self.setup_ruling(SECTIONS)
        stub, rc, out = self.judge_where_else(route(lambda prompt: ({"places": places}, None)))
        candidates = where_else_candidates(out)
        self.assertEqual(len(candidates), cap, "candidate lines: %d, want %d: one line per place up to the cap\n%s" % (len(candidates), cap, out))
        counts = [line for line in out.splitlines() if re.search(r"\b2 more places not shown\b", line)]
        self.assertEqual(len(counts), 1, "the count line for the places past the cap: %d, want 1\n%s" % (len(counts), out))
        self.assertEqual(rc, 0, "the cap changed the exit status to %s\n%s" % (rc, out))

    def test_a_new_decision_record_lands_and_makes_one_where_else_call(self):
        self.setup_landing(SECTIONS, {"docs/decisions/landed-place.md": record("pending", "landed-place")})
        self.assertIn("docs/decisions/landed-place.md", self.changed_paths(), "scope: the PR must add the decision record")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: a new decision record lands\n%s" % (len(where), out))
        self.assertIn("landed-place", where[0], "the where-else prompt does not carry the new record")

    def test_a_new_guard_rule_name_lands_and_makes_one_where_else_call(self):
        self.setup_landing({**SECTIONS, GUARD_PATH: GUARD_MAIN}, {}, later={GUARD_PATH: GUARD_FEAT})
        self.assertIn(GUARD_PATH, self.changed_paths(), "scope: the PR must change the guard file")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: a new guard rule name lands\n%s" % (len(where), out))
        self.assertIn("widget-slug-rule", where[0], "the where-else prompt does not carry the new guard rule name")

    def test_an_unchanged_anchor_sentence_makes_no_where_else_call(self):
        self.setup_landing({**SECTIONS, RULING_PATH: RULING_DOC}, {},
                           later={RULING_PATH: RULING_DOC + "\nA note under the rule that names no anchor.\n"})
        changed = self.changed_paths()
        self.assertIn(RULING_PATH, changed, "scope: the PR must edit the rule file")
        self.assertLessEqual(changed, {RULING_PATH, merge.RECORDS_PAGE}, "scope: the PR must change the rule file and its records page, nothing else")
        stub, rc, out = self.judge_where_else(route(no_places))
        self.assertEqual(where_else_calls(stub), [], "where-else calls: %d, want 0: no anchor sentence changed\n%s" % (len(where_else_calls(stub)), out))
        self.assertEqual(where_else_unknown_lines(out), [], "an unchanged anchor printed an UNKNOWN line\n" + out)
        self.assertEqual(where_else_candidates(out), [], "an unchanged anchor printed a candidate line\n" + out)

    def test_a_where_else_base_unknown_prints_one_unknown_line_and_the_merge_lands(self):
        self.setup_ruling(SECTIONS)
        real_git, reached = merge.git, []

        def base_unreadable(cwd, *a, **kw):
            if sys._getframe(1).f_code.co_name == "confirm" and a == ("rev-parse", "--verify", "-q", "origin/main^{commit}"):
                reached.append(a)
                return 1, ""
            return real_git(cwd, *a, **kw)
        self.assert_where_else_seam_unknown(base_unreadable, reached, "the base could not be read")

    def test_a_where_else_files_unknown_prints_one_unknown_line_and_the_merge_lands(self):
        self.setup_ruling(SECTIONS)
        real_git, reached = merge.git, []

        def names_unreadable(cwd, *a, **kw):
            if sys._getframe(1).f_code.co_name == "confirm" and a[:2] == ("diff", "--name-only"):
                reached.append(a)
                return 1, ""
            return real_git(cwd, *a, **kw)
        self.assert_where_else_seam_unknown(names_unreadable, reached, "the changed files could not be read")

    def test_seventy_five_records_are_capped_and_the_rest_are_named_as_not_judged(self):
        cap_records = self.where_else_limit("WHERE_ELSE_MAX_RECORDS")
        cap_chars = self.where_else_limit("WHERE_ELSE_MAX_CHARS")
        self.setup_landing(SECTIONS, {"docs/decisions/place-%02d.md" % i: big_record(i) for i in range(MANY_RECORDS)})
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: one call for the merge\n%s" % (len(where), out))
        self.assertLessEqual(len(where[0]), cap_chars,
                             "the where-else prompt is %d characters, want at most %d (WHERE_ELSE_MAX_CHARS)" % (len(where[0]), cap_chars))
        slugs = ["place-%02d" % i for i in range(MANY_RECORDS)]  # a claim may rename a record's file, but not its slug
        judged = [s for s in slugs if s in where[0]]
        self.assertEqual(judged, slugs[:cap_records],
                         "the where-else prompt judges %d records, want the first %d (WHERE_ELSE_MAX_RECORDS)" % (len(judged), cap_records))
        lines = [line for line in out.splitlines() if "too many records" in line]
        self.assertEqual(len(lines), 1, "lines that name too many records: %d, want 1: the cap never goes silent\n%s" % (len(lines), out))
        self.assertIn("too many records, judged first %d" % cap_records, lines[0],
                      "the too-many-records line does not say how many it judged: %r" % lines[0])
        not_judged = MANY_RECORDS - cap_records
        self.assertTrue(re.search(r"\b%d\b" % not_judged, lines[0]) and "not judged" in lines[0],
                        "the too-many-records line does not count the %d records not judged: %r" % (not_judged, lines[0]))

    def test_a_string_section_number_prints_on_the_candidate_line(self):
        reply = {"places": [{"path": "hooks/elsewhere.py", "section": "442", "why": "the same mistake"}]}
        self.setup_ruling(SECTIONS)
        stub, rc, out = self.judge_where_else(route(lambda prompt: (reply, None)))
        candidates = where_else_candidates(out)
        self.assertEqual(len(candidates), 1, "candidate lines: %d, want 1\n%s" % (len(candidates), out))
        self.assertIn("442", candidates[0], "the candidate line drops the section number the model gave as a string: %r" % candidates[0])

    def test_a_four_line_edit_of_an_existing_record_makes_no_where_else_call(self):
        self.setup_record_edit(4)
        self.assertIn("docs/decisions/first.md", self.changed_paths(), "scope: the PR must edit the existing record")
        stub, rc, out = self.judge_where_else(route(no_places))
        self.assertEqual(where_else_calls(stub), [], "where-else calls: %d, want 0: a four-line edit is under the threshold\n%s" % (len(where_else_calls(stub)), out))
        self.assertEqual(where_else_candidates(out), [], "a four-line edit printed a candidate line\n" + out)

    def test_a_record_edit_at_the_threshold_makes_one_where_else_call(self):
        threshold = self.where_else_limit("WHERE_ELSE_MIN_EDIT_LINES")
        self.assertEqual(threshold, 5, "the edit threshold is five lines, the value the spec gives")  # pinned: a read by name alone would follow a changed threshold
        self.setup_record_edit(threshold)
        self.assertIn("docs/decisions/first.md", self.changed_paths(), "scope: the PR must edit the existing record")
        stub, rc, out = self.judge_where_else(route(no_places))
        self.assertEqual(len(where_else_calls(stub)), 1,
                         "where-else calls: %d, want 1: an edit of %d lines is at the threshold\n%s" % (len(where_else_calls(stub)), threshold, out))

    def setup_record_delete(self):
        """The PR deletes the existing decision record, and the records page follows it."""
        self.setup_landing(SECTIONS, {})
        o = self.other
        sh(o, "git", "rm", "-q", "docs/decisions/first.md")
        sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-qm", "feat: drop the first record")
        sh(o, "git", "push", "-q", "origin", "feat")

    def test_a_failing_added_paths_read_prints_one_unknown_line_and_the_merge_lands(self):
        self.setup_landing(SECTIONS, {"docs/decisions/landed-place.md": record("pending", "landed-place")})
        real_git, reached = merge.git, []

        def added_read_fails(cwd, *a, **kw):
            if "--diff-filter=A" in a and a[-1] != os.path.dirname(SECTION_ON_MAIN):  # the section read (section_clash, `-- tests/guard`) also adds files: it runs for real
                reached.append(a)
                return 1, "the added-paths read failed"
            return real_git(cwd, *a, **kw)
        self.assert_where_else_seam_unknown(added_read_fails, reached, "git diff failed")

    def test_a_failing_numstat_read_prints_one_unknown_line_and_the_merge_lands(self):
        self.setup_landing(SECTIONS, {"docs/decisions/landed-place.md": record("pending", "landed-place")})
        real_git, reached = merge.git, []

        def counts_read_fails(cwd, *a, **kw):
            if "--numstat" in a:
                reached.append(a)
                return 1, "the changed-line read failed"
            return real_git(cwd, *a, **kw)
        self.assert_where_else_seam_unknown(counts_read_fails, reached, "git diff failed")

    def test_an_edit_of_three_added_and_two_removed_lines_lands(self):
        self.setup_landing(SECTIONS, {"docs/decisions/first.md": FIVE_LINE_EDIT})
        self.assertIn("docs/decisions/first.md", self.changed_paths(), "scope: the PR must edit the existing record")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: five changed lines (three added, two removed) is the threshold\n%s" % (len(where), out))
        self.assertIn("title: Renamed", where[0], "the where-else prompt does not carry the edited record")

    def test_a_changed_anchor_sentence_lands(self):
        self.setup_landing({**SECTIONS, RULING_PATH: RULING_DOC}, {}, later={RULING_PATH: CHANGED_RULE_DOC})
        self.assertIn(RULING_PATH, self.changed_paths(), "scope: the PR must change the rule file")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: a changed sentence before a known anchor lands\n%s" % (len(where), out))
        self.assertIn("or in a commit", where[0], "the where-else prompt does not carry the changed sentence")

    def test_a_changed_source_line_of_a_known_guard_rule_lands(self):
        self.setup_landing({**SECTIONS, GUARD_PATH: GUARD_FEAT}, {}, later={GUARD_PATH: GUARD_CHANGED})
        self.assertIn(GUARD_PATH, self.changed_paths(), "scope: the PR must change the guard file")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: a known rule name with a source line the base lacks lands\n%s" % (len(where), out))
        self.assertIn("twice", where[0], "the where-else prompt does not carry the changed guard line")

    def test_a_deleted_record_makes_no_where_else_call(self):
        self.setup_record_delete()
        self.assertFalse(os.path.exists(os.path.join(self.other, "docs", "decisions", "first.md")), "scope: the PR must delete the record")
        self.assertIn("docs/decisions/first.md", self.changed_paths(), "scope: the deletion must be in the PR's changed paths")
        stub, rc, out = self.judge_where_else(route(no_places))
        self.assertEqual(where_else_calls(stub), [], "where-else calls: %d, want 0: a deleted record lands nothing\n%s" % (len(where_else_calls(stub)), out))
        self.assertEqual(where_else_unknown_lines(out), [], "a deleted record printed a where-else UNKNOWN line\n" + out)
        self.assertEqual(rc, 0, "the deletion changed the exit status to %s\n%s" % (rc, out))

    def test_a_pure_rename_of_a_record_triggers_one_where_else_call(self):
        self.setup_landing(SECTIONS, {}, renames={"docs/decisions/first.md": "docs/decisions/renamed-first.md"})
        self.assertIn("docs/decisions/renamed-first.md", self.changed_paths(), "scope: the PR must move the record")
        stub, rc, out = self.judge_where_else(route(no_places))
        where = where_else_calls(stub)
        self.assertEqual(len(where), 1, "where-else calls: %d, want 1: the code counts the moved record's lines as changed\n%s" % (len(where), out))
        self.assertIn("renamed-first.md", where[0], "the where-else prompt does not carry the moved record")

    def test_a_backing_cited_in_the_wrong_case_reads_unknown(self):
        # Windows with core.symlinks off on a case-folding disk: BACKING is a tracked symlink, checked out as a plain file of its target text. A cite
        # in the wrong case names that plain file. The index matches the name case-insensitively and finds the link, so the cite reads unknown
        # rather than as the target text, which is a path outside the repo.
        marker = "OUTSIDE-LINK-6e0b.py"
        self.skip_unless_symlinks(marker)
        wrong = "src/widget.PY"
        wt = self.plain_link_clone({}, {BACKING: marker})
        if not os.path.lexists(os.path.join(wt, wrong)):  # a case-sensitive disk: the wrong-case name is made, as a case-folding disk already holds it
            put(os.path.join(wt, wrong), marker)
        self.assertTrue(os.path.isfile(os.path.join(wt, wrong)), "scope: the disk does not hold the wrong-case name %s" % wrong)
        self.assertTrue(sh(wt, "git", "ls-files", "-s", "--", BACKING).startswith("120000 "), "scope: the index does not hold %s as a symlink" % BACKING)
        self.assertIsNone(merge.read_backing(wt, wrong), "read_backing read the wrong-case cite %s as the link's target text" % wrong)

    def test_a_backing_cited_in_the_wrong_case_as_a_regular_file_is_read(self):
        # The same wrong-case cite to a tracked regular file names the same file on a case-folding disk, so its text is read.
        wrong = "src/widget.PY"
        wt = self.plain_link_clone({BACKING: BACKING_TEXT}, {})
        if not os.path.lexists(os.path.join(wt, wrong)):  # a case-sensitive disk: the wrong-case name is made, as a case-folding disk already holds it
            put(os.path.join(wt, wrong), BACKING_TEXT)
        self.assertTrue(os.path.isfile(os.path.join(wt, wrong)), "scope: the disk does not hold the wrong-case name %s" % wrong)
        self.assertTrue(sh(wt, "git", "ls-files", "-s", "--", BACKING).startswith("100644 "), "scope: the index does not hold %s as a regular file" % BACKING)
        self.assertEqual(merge.read_backing(wt, wrong), BACKING_TEXT, "read_backing did not read the wrong-case cite %s to the regular file %s" % (wrong, BACKING))

    def test_a_failed_index_lookup_of_a_cited_file_reads_unknown(self):
        # git cannot list the index entry of the cited file. The file is then not read from the disk: its cited line reads unknown, with the cause
        # the tool records. The fault covers only the lookups of the cited path, so the prose listing still runs.
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        real, reached = merge.git, []

        def failing_lookup(cwd, *args, **kwargs):
            if "ls-files" in args and any(BACKING in a for a in args):
                reached.append(args)
                return 1, "git ls-files failed (simulated)"
            return real(cwd, *args, **kwargs)
        stub = JudgeStub(verdict_for(3, "unbacked", "no cited file backs the line"))
        with unittest.mock.patch.object(merge, "git", failing_lookup), unittest.mock.patch.object(decision_watch, "invoke_model", stub):
            rc, out = self.run_capped()
        self.assertTrue(reached, "the index lookup of %s never ran: the case did not reach its seam" % BACKING)
        self.assertEqual(judged_row(out, PROSE, 3), ["merge: #7 prose judge, %s:3 unknown: the cited file %s cannot be read" % (PROSE, BACKING)],
                         "the line that cites %s is judged from the disk when git cannot list its index entry\n%s" % (BACKING, out))

    def test_a_governed_link_checked_out_as_a_plain_file_stays_out_of_the_judged_text(self):
        # AGENTS.md is a committed link, and Windows with core.symlinks off checks it out as a plain file of its target text. The prose listing
        # must not read that text as prose: it adds no judged line, so its text never reaches the model.
        marker = "OUTSIDE-LINK-6e0b.md"
        self.skip_unless_symlinks(marker)
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT}, links={"AGENTS.md": marker})
        sh(self.co, "git", "config", "core.symlinks", "false")  # the merge's worktree is checked out from this clone, so its checkout writes the link as a plain file
        stub, rc, out = self.judge(verdict_for(3, "holds"))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1: the line that cites %s is the only judged line\n%s" % (len(stub.prompts), BACKING, out))
        self.assertIn(PROSE, stub.prompts[0], "scope: the one call does not name %s" % PROSE)
        self.assertNotIn(marker, "".join(stub.prompts), "the link text of AGENTS.md reached the model prompt\n" + out)

    def test_where_else_read_gives_no_text_for_a_link_checked_out_as_a_plain_file(self):
        # The where-else judge reads a rule file's text through where_else_read. A link checked out as a plain file holds its target text on disk,
        # and that text is not the rule file's text.
        marker = "OUTSIDE-LINK-6e0b.md"
        self.skip_unless_symlinks(marker)
        wt = self.plain_link_clone({}, {RULING_PATH: marker})
        self.assertEqual(sh(wt, "git", "ls-files", "-s", "--", RULING_PATH).split()[0], "120000", "scope: the index does not hold %s as a symlink" % RULING_PATH)
        self.assertTrue(os.path.isfile(os.path.join(wt, RULING_PATH)), "scope: the disk does not hold %s as a plain file" % RULING_PATH)
        self.assertIsNone(merge.where_else_read(wt, RULING_PATH), "where_else_read gave the link's target text as the text of %s" % RULING_PATH)

    def test_where_else_evidence_skips_a_section_link_checked_out_as_a_plain_file(self):
        # The where-else prompt names each guard section file by its first line. A section that is a link on a core.symlinks-off checkout holds its
        # target text on disk, and that text is not a section's first line.
        marker = "OUTSIDE-LINK-6e0b.py"
        plain = os.path.dirname(SECTION_PATH) + "/s00443-plain.py"
        self.skip_unless_symlinks(marker)
        wt = self.plain_link_clone({plain: "# section 443\n"}, {SECTION_PATH: marker})
        self.assertEqual(sh(wt, "git", "ls-files", "-s", "--", SECTION_PATH).split()[0], "120000", "scope: the index does not hold %s as a symlink" % SECTION_PATH)
        rows = merge.where_else_evidence(wt)
        self.assertIn("%s: # section 443" % plain, rows, "scope: where_else_evidence does not list the regular section file %s: %r" % (plain, rows))
        self.assertEqual([row for row in rows if SECTION_PATH in row], [], "where_else_evidence listed the link %s with its target text: %r" % (SECTION_PATH, rows))


# A reply may repeat a line's verdict. Entries that agree count the line once; entries that conflict read the line as no readable verdict.
STALE_ENTRY = ("stale", "the cited file says otherwise")


HOLDS_ENTRY = ("holds", "the cited file agrees")


UNBACKED_ENTRY = ("unbacked", "no cited file backs it")


def answering_many(entries_of):
    """Like answering: `entries_of(path, line)` gives the (verdict, why) entries the reply carries for that line, in reply order. Two or more
    entries repeat the line. An empty list leaves the line out of the reply, so it reads skipped."""
    def answer(prompt):
        rows = []
        for path, number in judged_pairs(prompt):
            for verdict, why in entries_of(path, number):
                rows.append({"path": path, "line": number, "verdict": verdict, "why": why})
        return {"verdicts": rows}, None
    return answer


def findings_at(out, path, number):
    """The prose-judge finding lines that name `path` at line `number`. A line the model holds prints none."""
    return [line for line in finding_lines(out) if "%s:%d " % (path, number) in line]


class ProseJudgeVerdicts(ProseJudgeFixture):
    """merge.py prose_judge_run keeps the last entry a reply gives a line, so a repeat is read silently. Entries that agree count the line
    once. Entries that conflict read the line as no readable verdict. A raise out of prose_judge_calls counts the lines it leaves unjudged.
    Every case stays report-only: rc 0, and the merge lands."""

    def test_agreeing_duplicate_verdicts_count_once(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(answering_many(lambda path, n: [STALE_ENTRY, STALE_ENTRY] if n == 3 else []))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assertEqual(len(findings_at(out, PROSE, 3)), 1, "the report names %s:3 %d times, want once: the two entries agree\n%s" % (PROSE, len(findings_at(out, PROSE, 3)), out))
        self.assertEqual(prose_unknown_lines(out), [], "agreeing entries read a line UNKNOWN\n" + out)
        self.assertEqual(rc, 0, out)

    def test_conflicting_duplicates_read_unknown_when_the_last_holds(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(answering_many(lambda path, n: [STALE_ENTRY, HOLDS_ENTRY] if n == 3 else []))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, CAUSE_NO_VERDICT)])
        self.assertEqual(findings_at(out, PROSE, 3), [], "the report names %s:3 from one of two conflicting verdicts\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    def test_conflicting_duplicates_read_unknown_when_the_last_is_stale(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(answering_many(lambda path, n: [HOLDS_ENTRY, STALE_ENTRY] if n == 3 else []))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, CAUSE_NO_VERDICT)])
        self.assertEqual(findings_at(out, PROSE, 3), [], "the report names %s:3 from the last of two conflicting verdicts\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    def test_agreeing_pair_then_a_different_verdict_reads_unknown(self):
        self.setup_range({PROSE: CITE_DOC}, {BACKING: BACKING_TEXT})
        stub, rc, out = self.judge(answering_many(lambda path, n: [STALE_ENTRY, STALE_ENTRY, HOLDS_ENTRY] if n == 3 else []))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, CAUSE_NO_VERDICT)])
        self.assertEqual(findings_at(out, PROSE, 3), [], "the report names %s:3 though its entries conflict\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    def test_a_conflicting_line_leaves_the_other_lines_their_verdicts(self):
        self.setup_range({PROSE: cited_lines(3)}, {BACKING: BACKING_TEXT})  # the cited lines are 3, 4 and 5
        entries = {3: [STALE_ENTRY], 4: [STALE_ENTRY, HOLDS_ENTRY], 5: [UNBACKED_ENTRY]}
        stub, rc, out = self.judge(answering_many(lambda path, n: entries.get(n, [])))
        self.assertEqual(len(stub.prompts), 1, "model calls: %d, want 1 for one selected file" % len(stub.prompts))
        self.assert_unknown_count(out, 1, [(1, CAUSE_NO_VERDICT)])
        self.assertEqual(len(findings_at(out, PROSE, 3)), 1, "the report does not name %s:3, which the reply gives one stale verdict\n%s" % (PROSE, out))
        self.assertEqual(len(findings_at(out, PROSE, 5)), 1, "the report does not name %s:5, which the reply gives one unbacked verdict\n%s" % (PROSE, out))
        self.assertEqual(findings_at(out, PROSE, 4), [], "the report names %s:4, whose two verdicts conflict\n%s" % (PROSE, out))
        self.assertEqual(rc, 0, out)

    def test_a_raise_out_of_the_judge_calls_counts_its_lines_unknown(self):
        self.setup_range(three_call_files(), {BACKING: BACKING_TEXT})
        planned = []

        def calls_that_cannot_start(decision_watch_module, prompts):
            planned.extend(prompts)
            raise RuntimeError("the judge's thread pool could not start")

        self.assertTrue(hasattr(merge, "_pj"), PJ_UNBOUND)
        with unittest.mock.patch.object(merge._pj, "prose_judge_calls", calls_that_cannot_start):
            stub, rc, out = self.judge(holds_every_line, cap=None)
        self.assertEqual(len(planned), 3, "planned calls: %d, want 3 (%s)" % (len(planned), PACK_PICK))
        self.assertEqual(sum(len(judged_pairs(prompt)) for prompt in planned), 3 * CALL_LINES, "the planned calls do not hold every cited line (%s)" % PACK_PICK)
        self.assert_unknown_total(out, 3 * CALL_LINES)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge did not land after the calls could not start\n" + out)


# The where-else judge's fixtures. RULING_DOC is the claim-at-merge rule as CLAUDE.md states it, with its anchor line. SECTIONS is one
# guard section file on main, the other number-minting place. WHERE_ELSE_REPLY is the reply shape the where-else judge reads: a `places` list.
RULING_PATH = "CLAUDE.md"


RULING_DOC = ("# Rules\n\nNever allocate a numbered record on a branch. Write a slug of 32 characters or fewer. "
              "Claim the number at merge.<!-- rule:git-slug-then-claim-number --> Ids, not paths.\n")


SECTIONS = {SECTION_PATH: "# section 442\nFAMILY = \"lane-title\"\n"}


WHERE_ELSE_REPLY = {"places": [{"path": SECTION_PATH, "section": 442,
                                "why": "the guard suite numbers its sections the way the rule numbers records"}]}


CAUSE_TIMED_OUT, CAUSE_MODEL_ERROR, CAUSE_NO_VERDICT = UNKNOWN_CAUSES[0], UNKNOWN_CAUSES[1], UNKNOWN_CAUSES[2]  # the buckets of UNKNOWN_CAUSES, by name


def no_places(prompt):
    return {"places": []}, None


GUARD_PATH = "hooks/guard.py"


GUARD_MAIN = "def check(ctx):\n    return None\n"


GUARD_FEAT = GUARD_MAIN + 'def widget(ctx):\n    return refuse(ctx, "a widget was made", "widget-slug-rule")\n'


MANY_RECORDS = 75  # decision records one PR lands, for the cap case


GUARD_CHANGED = GUARD_MAIN + 'def widget(ctx):\n    return refuse(ctx, "a widget was made twice", "widget-slug-rule")\n'  # the same rule name, its source line changed


CHANGED_RULE_DOC = ("# Rules\n\nNever allocate a numbered record on a branch, or in a commit. Write a slug of 32 characters or fewer. "
                    "Claim the number at merge.<!-- rule:git-slug-then-claim-number --> Ids, not paths.\n")  # the same anchor, its sentence changed


FIVE_LINE_EDIT = "---\nid: D-001\nslug: first\ntitle: Renamed\n---\nbody, reworded\nan added line\n"  # record("D-001", "first") with two lines changed and one added: the slug stays, a numbered record keeps its key


def big_record(i):
    """A decision record of about 4 KB, so that 75 of them could not fit any sensible prompt."""
    body = "".join("Sentence %d of place %d keeps this record long enough to matter.\n" % (k, i) for k in range(60))
    return "---\nid: pending\nslug: place-%02d\ntitle: Place %02d\n---\n%s" % (i, i, body)


class WhereElseStub(JudgeStub):
    """A JudgeStub that answers a where-else call only when it asks in the PLACES shape. Any other shape reads as a call with no answer, so
    a case that drops the shape fails on its own count, not on a quiet pass. Each call's shape is kept in `shapes`."""
    def __call__(self, prompt, *args, **kwargs):
        if SECTION_PATH in prompt and kwargs.get("shape") is not decision_watch.PLACES:
            self.prompts.append(prompt)
            self.shapes.append(kwargs.get("shape"))
            return None, "stub: the where-else call did not ask in the PLACES shape"
        return super().__call__(prompt, *args, **kwargs)


def where_else_calls(stub):
    """The where-else prompts a stub took: the ones that name SECTION_PATH, the evidence every where-else prompt carries."""
    return [p for p in stub.prompts if SECTION_PATH in p]


def where_else_shapes(stub):
    return [s for p, s in zip(stub.prompts, stub.shapes) if SECTION_PATH in p]


def where_else_unknown_lines(out):
    """The merge's where-else UNKNOWN lines. The prose judge's own UNKNOWN lines do not name the where-else judge."""
    return [line for line in out.splitlines() if "UNKNOWN" in line and re.search(r"where[ -]else", line, re.I)]


def where_else_candidates(out):
    """The merge's candidate lines from the where-else judge: each names a candidate and no UNKNOWN."""
    return [line for line in out.splitlines() if "candidate" in line.lower() and "UNKNOWN" not in line]


NAMED = "hooks/x.py"  # a tracked code path that a prose line names in backticks


NAMED_DOC = "# Named notes\n\nThe runner is `hooks/x.py` `run_all` and returns 3.\n"  # the named line is line 3


THREE_NAMED_DOC = ("# Named notes\n\nThe runner is `hooks/a.py` `run_all` and returns 3.\n\n"
                   "The runner is `hooks/b.py` `run_all` and returns 3.\n\nThe runner is `hooks/c.py` `run_all` and returns 3.\n")  # lines 3, 5, 7


SIDE_PROSE = "docs/notes/side.md"  # governed prose on main, so the range has a base to diff against


def numbered_source(tag, count, named=(), width=0):
    """A source file of `count` lines, each `<tag><NNN> = <n>`, padded with `z` to `width` characters when it is shorter. A line in
    `named` calls run_all as well. Each token such as `xs012` is unique in the file, so a case finds a line by its token, never by
    its place in the prompt."""
    rows = (f"{tag}{n:03d} = run_all({n})" if n in named else f"{tag}{n:03d} = {n}" for n in range(1, count + 1))
    return "\n".join(row.ljust(width, "z") for row in rows) + "\n"


def tokens(text, tag):
    """The distinct `<tag><NNN>` tokens in `text`, in the order they first appear."""
    return list(dict.fromkeys(re.findall(r"\b%s\d{3}\b" % tag, text)))


def excerpt_rows(text, path):
    """The rows under the excerpt header that names `path`, in order, each without its indent. An excerpt ends at the first
    line with no indent. [] when the prompt has no such header."""
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line.startswith("  lines of %s " % path)), None)
    if start is None:
        return []
    rows = []
    for line in lines[start + 1:]:
        if not line.startswith("    "):
            break
        rows.append(line[4:])
    return rows


class ProseJudgePrompt(unittest.TestCase):
    """merge.prose_judge_prompt for a line that cites nothing and names a path and a name in backticks. No git and no model:
    the `read` hook serves the text of each path it knows, and every other path reads as missing. The tree is not on disk, so
    the excerpt can only come through the hook."""
    WT = os.path.join(os.sep, "no-such-tree-for-prose-judge")

    def prompt(self, by_line, served):
        reads = []

        def read(wt, backing):
            reads.append((wt, backing))
            return served.get(backing)
        text = merge.prose_judge_prompt(self.WT, "docs/notes/named.md", by_line, read=read)
        return text, reads

    def test_a_named_path_with_no_cite_gets_the_lines_around_the_name(self):
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: numbered_source("xs", 30, named={12})})
        self.assertIn("Line 5: " + line, text, "scope: the prompt does not carry the named line")
        got = tokens(text, "xs")
        self.assertEqual(got, ["xs%03d" % n for n in range(9, 16)],
                         "the excerpt of %s is %s, want lines 9 to 15 around the line that holds run_all" % (NAMED, got))

    def test_the_excerpt_is_read_through_the_read_hook_for_the_named_path(self):
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: numbered_source("xs", 30, named={12})})
        self.assertIn((self.WT, NAMED), reads, "the read hook was never asked for %s at the judged tree: asked for %s" % (NAMED, reads))
        self.assertTrue(tokens(text, "xs"), "no excerpt of %s came through the read hook" % NAMED)

    def test_an_excerpt_is_at_most_forty_lines_per_path(self):
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: numbered_source("xs", 200, named=range(1, 201))})
        got = tokens(text, "xs")
        self.assertGreater(len(got), 0, "no excerpt of %s, so the cap is not seen" % NAMED)
        self.assertLessEqual(len(got), 40, "the excerpt of %s has %d lines, want at most 40" % (NAMED, len(got)))

    def test_a_named_path_that_is_missing_or_empty_adds_no_excerpt_and_no_error(self):
        line = "`hooks/missing.py` `hooks/empty.py` `hooks/x.py` `run_all` returns 3"
        served = {"hooks/empty.py": "", NAMED: numbered_source("xs", 30, named={12})}  # hooks/missing.py is not served at all
        text, reads = self.prompt({5: (line, [])}, served)
        self.assertIn("Line 5: " + line, text, "scope: the prompt does not carry the named line")
        got = tokens(text, "xs")
        self.assertEqual(got, ["xs%03d" % n for n in range(9, 16)],
                         "the excerpt of %s is %s, want lines 9 to 15 next to the missing and empty paths" % (NAMED, got))

    def test_a_path_the_line_cites_gets_no_second_excerpt(self):
        line = "`src/widget.py` `hooks/x.py` `run_all` returns 3 (read src/widget.py:4)"
        served = {"src/widget.py": numbered_source("ws", 30, named={12}), NAMED: numbered_source("xs", 30, named={12})}
        text, reads = self.prompt({5: (line, ["read src/widget.py:4"])}, served)
        self.assertIn("Line 5: " + line, text, "scope: the prompt does not carry the named line")
        self.assertEqual(tokens(text, "xs"), ["xs%03d" % n for n in range(9, 16)],
                         "scope: the named excerpt of %s is missing, so the cited path cannot be compared" % NAMED)
        self.assertIn("ws004 = 4", text, "the cited line ws004 of src/widget.py:4 is missing")
        self.assertEqual(tokens(text, "ws"), ["ws004"],
                         "src/widget.py has %s in the prompt, want only its cited line ws004" % tokens(text, "ws"))

    def test_the_stale_verdict_counts_the_code_or_text_shown_below(self):
        text, reads = self.prompt({3: ("A note with no cite.", [])}, {})
        self.assertIn("the code or text shown below says otherwise (stale)", text,
                      "the verdict wording does not count a shown excerpt as text the line can be stale against")
        self.assertNotIn("the cited text now says otherwise", text, "the verdict wording still names only the cited text")

    def test_an_excerpt_row_longer_than_200_characters_is_cut_to_200_with_a_marker(self):
        # A one-line file of 250 KB, under the size skip, names run_all on its only line. The row keeps its first 200 characters,
        # then a marker, and the prompt stays under 12 KB. assertTrue, not assertIn, so a failure does not print the whole prompt.
        source = "run_all " + "y" * (250 * 1024)
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: source})
        self.assertTrue(("    1: " + source[:200]) in text, "the excerpt row of %s does not start with the first 200 characters of its line" % NAMED)
        self.assertFalse(("y" * 201) in text, "the excerpt of %s carries more than 200 characters of its one line" % NAMED)
        rows = [r for r in excerpt_rows(text, NAMED) if r.startswith("1: ")]
        self.assertEqual(len(rows), 1, "the excerpt of %s has %d rows for line 1, want one" % (NAMED, len(rows)))
        self.assertGreater(len(rows[0]), len("1: ") + 200, "the cut row of %s has no marker after its 200 characters" % NAMED)
        self.assertLess(len(rows[0]), len("1: ") + 200 + 80, "the cut row of %s carries more than a 200-character cut and a marker" % NAMED)
        size = len(text.encode("utf-8"))
        self.assertLess(size, 12 * 1024, "the prompt is %d bytes for one 250 KB line, want under 12 KB" % size)

    def test_a_named_file_over_256_kilobytes_gets_no_excerpt_and_a_one_line_note(self):
        # A one-line file of 2 MB names run_all. Its excerpt is skipped for size, one line of the prompt says so, and the prompt stays under 12 KB.
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: "run_all " + "y" * (2 * 1024 * 1024)})
        self.assertIn("Line 5: " + line, text, "scope: the prompt does not carry the named line")
        self.assertFalse(("lines of %s " % NAMED) in text, "the prompt carries an excerpt of %s, a file over 256 KB" % NAMED)
        notes = [n for n in text.split("\n") if "skipped" in n and "size" in n and NAMED in n]
        self.assertEqual(len(notes), 1, "the prompt has %d lines that say %s was skipped for size, want one" % (len(notes), NAMED))
        size = len(text.encode("utf-8"))
        self.assertLess(size, 12 * 1024, "the prompt is %d bytes for a 2 MB file, want under 12 KB" % size)

    def test_a_named_file_at_256_kilobytes_is_still_excerpted(self):
        # The size skip starts above 256 KB, so a file of exactly 256 KB keeps its excerpt.
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: "run_all " + "y" * (256 * 1024 - len("run_all "))})
        self.assertTrue(("lines of %s " % NAMED) in text, "no excerpt of %s, though the file is exactly 256 KB" % NAMED)

    def test_a_path_named_by_many_lines_is_read_once(self):
        # Three lines name hooks/x.py and two name a path that is not served. Each path is read once in the one prompt build,
        # and the excerpt of hooks/x.py still reaches the prompt.
        line = "`hooks/x.py` `run_all` returns 3"
        missing = "`hooks/missing.py` `run_all` returns 3"
        by_line = {5: (line, []), 7: (line, []), 9: (line, []), 11: (missing, []), 13: (missing, [])}
        text, reads = self.prompt(by_line, {NAMED: numbered_source("xs", 30, named={12})})
        self.assertEqual(reads.count((self.WT, NAMED)), 1,
                         "the read hook was asked for %s %d times for three lines that name it, want once" % (NAMED, reads.count((self.WT, NAMED))))
        self.assertEqual(reads.count((self.WT, "hooks/missing.py")), 1,
                         "the read hook was asked for hooks/missing.py %d times for two lines that name it, want once"
                         % reads.count((self.WT, "hooks/missing.py")))
        self.assertEqual(tokens(text, "xs"), ["xs%03d" % n for n in range(9, 16)],
                         "the excerpt of %s is %s, want lines 9 to 15" % (NAMED, tokens(text, "xs")))

    def test_an_excerpt_cut_by_the_row_cap_ends_with_a_marker_line(self):
        # Every tenth line of a 200-line file names run_all. The windows do not touch, so the 40-row cap drops the later ones,
        # and the excerpt ends with a line that says more matches were left out.
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: numbered_source("xs", 200, named=range(10, 201, 10))})
        rows = excerpt_rows(text, NAMED)
        numbered = [r for r in rows if re.match(r"\d+: ", r)]
        self.assertGreater(len(numbered), 0, "no excerpt rows of %s" % NAMED)
        self.assertLessEqual(len(numbered), 40, "the excerpt of %s has %d numbered rows, want at most 40" % (NAMED, len(numbered)))
        last = rows[-1] if rows else None
        self.assertTrue(last is not None and not re.match(r"\d+: ", last) and last != "...",
                        "the excerpt of %s ends with %r, want a marker line after its last row" % (NAMED, last))
        self.assertIn("left out", last or "", "the marker line %r does not say more matches were left out" % last)

    def test_an_excerpt_that_fits_the_cap_has_no_marker_line(self):
        # Ten rows fit under the cap, so the excerpt ends at its last numbered row and no marker follows.
        line = "`hooks/x.py` `run_all` returns 3"
        text, reads = self.prompt({5: (line, [])}, {NAMED: numbered_source("xs", 30, named={12})})
        self.assertEqual(excerpt_rows(text, NAMED)[-1:], ["15: xs015 = 15"], "the excerpt of %s does not end at its last numbered row" % NAMED)
        self.assertFalse("left out" in text, "the prompt has a marker line though no row of %s was left out" % NAMED)


class OrderLock(merge.GitLock):
    """A GitLock that appends "release" to `events` on each release, so a case can order a model call against it."""
    events = None

    def release(self, b, token):
        self.events.append("release")
        return super().release(b, token)


TWO_CITE_DOC = ("# Cloud notes\n\nCloud sessions cannot push to main (read src/widget.py:4).\n\n"
                "Cloud sessions cannot push to main (read src/widget.py:2).\n")  # the cites are on lines 3 and 5


OTHER_PROSE = "docs/notes/other.md"  # a second governed file, judged in the same merge


LANE_A, LANE_B, LANE_C, LANE_D, LANE_E = ["docs/notes/%s.md" % c for c in "abcde"]  # five governed files one range adds, sorted a to e


THREE_CITE_DOC = ("# Cloud notes\n\nCloud sessions cannot push to main (read src/widget.py:4).\n\n"
                  "Cloud sessions cannot push to main (read src/widget.py:2).\n\n"
                  "Cloud sessions cannot push to main (read src/widget.py:3).\n")  # the cites are on lines 3, 5 and 7


C0_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f]")  # C0 control characters, but not tab (\x09) or newline (\x0a)


def controls(text):
    """The C0 control characters in `text`, in order."""
    return C0_CONTROL.findall(text)


if __name__ == "__main__":
    unittest.main(testLoader=tm.shard_loader("MERGE_SHARD"))  # MERGE_SHARD=<i>/<n> runs every n-th case, as the CI shards of test_merge.py do
