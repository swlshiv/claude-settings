"""Pins for the hang shell: a run step's script runs under bin/verdict's hang stop, with its output live (decision hang-stop;
decision time-limits-end-hangs-only: remove all time caps and use the same hang detection on every job).

Wiring (HangShellWiring): each workflow file declares one top-level defaults.run.shell that calls bin/hang-shell through
os.environ['GITHUB_WORKSPACE']. No job overrides it. A step with its own shell: names its shell and calls the wrapper. Each run
step of a composite action in actions/ does the same. Named failure: a run step runs under a shell with no hang stop.

Behaviour (HangShellBehaviour): the step's shell line, run on a script, keeps the exit code, the live output, the GITHUB_ENV write
and the failure of a mid-script error, and stops a silent step with a HANG line. The shell line is the one the workflow declares,
or the runner's own `bash -e` when none is declared. So the four controls also pass on the old code. Only the silent stop is red
there.
"""
import http.server
import os
import queue
import re
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import _nowindow  # noqa: E402  the hang stop's exit code and its HANG line (hooks/_nowindow.py)
import workflow_steps as ws  # noqa: E402  the one home of the step parser

RUN_FOLDER = _test_temp.run_folder()
# The limit of git's silence stop, in bytes a second (decision hang-stop). 1: what the files carry where the constant is absent.
LOW_SPEED_LIMIT = getattr(_nowindow, "LOW_SPEED_LIMIT", 1)
# The files a child repo copies the two lines from, and how many times each holds the pair.
STOP_COPIES = {"skills/ios-apps/templates/.github/workflows/ios.yml.tmpl": 1, "actions/stamp/README.md": 1,
               "skills/ci-hygiene/snippets.md": 2}
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")
ACTIONS = os.path.join(ROOT, "actions")
WRAPPER = "bin/hang-shell"
SHELL_NAMES = ("bash", "pwsh", "powershell")
# A step that must run before actions/checkout cannot reach the wrapper, which is in the checkout. Each such step is named here with
# its reason. None today: every run step of every workflow runs after its job's checkout.
PRE_CHECKOUT_EXCEPTIONS = {}
HANG_CAP = 30  # a silent step is stopped at 2 s; 30 s sits well above that and well below a run that is never stopped
HANG_SECONDS = "2"
RUN_CAP = 120  # the one case that runs a script to its end on any runner: a pwsh start is seconds, so 120 s sits well above a run
WIN_SKIP = "the controls run a POSIX bash script; Windows runs its steps in pwsh, which HangShellWiring pins"


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def workflow_texts():
    return {n: read(os.path.join(".github", "workflows", n)) for n in sorted(os.listdir(WORKFLOWS)) if n.endswith((".yml", ".yaml"))}


def jobs_of(text):
    m = re.search(r"^jobs:[ \t]*$(.*)", text, re.M | re.S)
    return re.findall(r"^  ([\w-]+):[ \t]*$", m.group(1) if m else "", re.M)


def top_default_shell(text):
    """The value of the top-level defaults.run.shell, or None. A block scalar (`|`, `|-`) is read as its lines joined by a space."""
    m = re.search(r"^defaults:[ \t]*$\n^  run:[ \t]*$\n^    shell:[ \t]*(.*)$", text, re.M)
    if not m:
        return None
    head = ws.drop_comment(m.group(1)).strip()
    if head[:1] in ("|", ">"):
        body = []
        for line in text[m.end() + 1:].split("\n"):
            if line.startswith("      "):
                body.append(line.strip())
            elif line.strip():
                break
        return " ".join(body)
    return head.strip("'\"")


def job_default_shell(block):
    """The value of a job's own defaults.run.shell, or None when the job has no defaults block."""
    m = re.search(r"^    defaults:[ \t]*$\n^      run:[ \t]*$\n^        shell:[ \t]*(.*)$", block, re.M)
    return None if not m else ws.drop_comment(m.group(1)).strip().strip("'\"")


def wrapped(value, shell):
    """True when a shell line calls the wrapper, ends with the script argument, and names the shell it wraps."""
    return bool(value) and WRAPPER in value and value.rstrip().endswith("{0}") and re.search(r"\b%s\b" % shell, value) is not None


OWN_SHELL = re.compile(r"^(?:      - |        )shell:[ \t]*(.*?)[ \t]*$", re.M)  # the raw value: step_key reads only the shell a wrapper runs


def own_shell_line(step):
    """A step's own `shell:` value as written, or None. step_key gives the shell name a hang-shell line wraps, not the line."""
    m = OWN_SHELL.search(step)
    return m.group(1).strip("'\"") if m else None


def own_shell_refusal(raw):
    """None when a step's own shell value calls the hang shell with the shell it wraps and the script argument {0}; else why not."""
    shell = ws.shell_name(raw)
    if shell not in SHELL_NAMES:
        return "has shell %r, which is not one of %s" % (raw, SHELL_NAMES)
    if not wrapped(raw, shell):
        return "has shell %r, which does not call %s with the step's own shell and the script argument {0}" % (raw, WRAPPER)
    return None


def run_steps(text):
    """(job, step name, step text, after a checkout) for each run step of each job of one workflow file."""
    rows = []
    for job in jobs_of(text):
        after_checkout = False
        for st in ws.step_blocks(ws.job_block(text, job) or ""):
            if re.search(r"uses:\s*[\"']?actions/checkout", st):
                after_checkout = True
            elif ws.run_body(st) is not None:
                rows.append((job, ws.step_key(st, "name") or "", st, after_checkout))
    return rows


def composite_run_steps():
    """(action file, step name, shell value) for each run step of each composite action under actions/."""
    rows = []
    for name in sorted(os.listdir(ACTIONS)):
        path = os.path.join(ACTIONS, name, "action.yml")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if "using: composite" not in text:
            continue
        for chunk in re.split(r"^    - ", text.split("  steps:", 1)[-1], flags=re.M)[1:]:
            if re.search(r"^      run:", chunk, re.M):
                sh = re.search(r"^      shell:[ \t]*(.*?)[ \t]*$", chunk, re.M)
                title = re.search(r"^(?:    - )?name:[ \t]*(.*?)[ \t]*$", "    - " + chunk, re.M)
                rows.append((os.path.join("actions", name, "action.yml"), title.group(1) if title else "", sh.group(1) if sh else None))
    return rows


WINDOWS_LAUNCHER = "python"  # the one launcher every Windows runner has: setup-python puts python.exe on PATH, python3 is a Store alias there
NOT_WINDOWS = re.compile(r"runner\.os\s*!=\s*'Windows'")  # an `if:` that keeps a step off Windows
COPIED_PYTHON3 = re.compile(r"python3\.exe")  # the copy a Windows leg makes so that a `python3` launcher starts there (lane-touched-tests.yml)


def launcher_of(value):
    """The launcher a hang-shell line starts with: `python3` in `python3 -I -c ...`."""
    return value.split()[0]


def windows_capable(block):
    """True when a job may run on a Windows runner: its runs-on names windows, or it runs a matrix that may hold one."""
    m = re.search(r"^    runs-on:[ \t]*(.*)$", block, re.M)
    return bool(m) and ("windows" in m.group(1).lower() or "matrix" in m.group(1))


def python3_forms_windows_cannot_start(text):
    """(job, step) for each run step of one workflow whose job may run on Windows and that starts the hang shell with `python3`,
    where no step before it in the job copies python.exe to python3.exe and no `if:` keeps it off Windows."""
    found = []
    top = top_default_shell(text)
    for job in jobs_of(text):
        block = ws.job_block(text, job) or ""
        if not windows_capable(block):
            continue
        copied, job_shell = False, job_default_shell(block)
        for st in ws.step_blocks(block):
            body = ws.run_body(st)
            if body is None:
                continue
            value = own_shell_line(st) or job_shell or top
            guarded = NOT_WINDOWS.search(ws.step_key(st, "if") or "") is not None
            if value and WRAPPER in value and launcher_of(value) != WINDOWS_LAUNCHER and not (copied or guarded):
                found.append((job, ws.step_key(st, "name") or ""))
            copied = copied or COPIED_PYTHON3.search(body) is not None
    return found


def composite_python3_steps():
    """(action folder, step title, the step's `if:` value or None) for each run step of each composite action under actions/ that
    starts the hang shell with `python3`. Each step is read from its own chunk, the way composite_run_steps reads it."""
    rows = []
    for name in sorted(os.listdir(ACTIONS)):
        if not os.path.isfile(os.path.join(ACTIONS, name, "action.yml")):
            continue
        text = read(os.path.join("actions", name, "action.yml"))
        if "using: composite" not in text:
            continue
        for chunk in re.split(r"^    - ", text.split("  steps:", 1)[-1], flags=re.M)[1:]:
            sh = re.search(r"^      shell:[ \t]*(.*?)[ \t]*$", chunk, re.M)
            if not re.search(r"^      run:", chunk, re.M) or not sh or WRAPPER not in sh.group(1):
                continue
            if launcher_of(sh.group(1).strip("'\"")) == WINDOWS_LAUNCHER:
                continue
            title = re.search(r"^(?:    - )?name:[ \t]*(.*?)[ \t]*$", "    - " + chunk, re.M)
            cond = re.search(r"^      if:[ \t]*(.*?)[ \t]*$", chunk, re.M)
            rows.append((name, title.group(1) if title else "", cond.group(1) if cond else None))
    return rows


class HangShellWiring(unittest.TestCase):
    """Every run step reaches the hang stop: through the one top-level default, or through its own shell: line that calls the wrapper."""

    def setUp(self):
        self.texts = workflow_texts()
        self.assertTrue(self.texts, "no workflow file in .github/workflows, so the wiring proves nothing")

    def test_every_workflow_declares_one_top_level_hang_shell_default(self):
        for name, text in self.texts.items():
            with self.subTest(workflow=name):
                value = top_default_shell(text)
                self.assertIsNotNone(value, "%s has no top-level defaults.run.shell: every run step then runs under plain bash, with no hang stop" % name)
                self.assertIn(WRAPPER, value, "%s: defaults.run.shell %r does not call %s" % (name, value, WRAPPER))
                self.assertIn("GITHUB_WORKSPACE", value, "%s: defaults.run.shell %r does not find the wrapper through GITHUB_WORKSPACE" % (name, value))
                self.assertTrue(value.endswith("{0}"), "%s: defaults.run.shell %r does not end with the script argument {0}" % (name, value))

    def test_no_job_overrides_the_default_with_a_shell_that_skips_the_wrapper(self):
        for name, text in self.texts.items():
            for job in jobs_of(text):
                with self.subTest(workflow=name, job=job):
                    value = job_default_shell(ws.job_block(text, job) or "")
                    if value is not None:
                        self.assertTrue(wrapped(value, "bash") or wrapped(value, "pwsh") or wrapped(value, "powershell"),
                                        "%s / %s: its own defaults.run.shell %r does not call %s" % (name, job, value, WRAPPER))

    def test_every_run_step_inherits_the_hang_shell_or_names_its_own_wrapped_shell(self):
        # The control: a bare shell is refused, and a wrapped one is accepted, so the check is not a pass for every line.
        self.assertIsNotNone(own_shell_refusal("bash"), "a bare `shell: bash` passes the check, so it would miss a step with no hang stop")
        self.assertIsNone(own_shell_refusal('python3 -I -c "import runpy; runpy.run_path(\'bin/hang-shell\', run_name=\'__main__\')" pwsh {0}'),
                          "a wrapped pwsh shell line is refused")
        top = {name: top_default_shell(text) for name, text in self.texts.items()}
        for name, text in self.texts.items():
            for job, step, st, after_checkout in run_steps(text):
                with self.subTest(workflow=name, job=job, step=step):
                    key = (name, job, step)
                    if not after_checkout:
                        self.assertIn(key, PRE_CHECKOUT_EXCEPTIONS, "%s / %s / %r runs before checkout, so it cannot reach the wrapper, and no "
                                      "exception names it (PRE_CHECKOUT_EXCEPTIONS)" % key)
                        continue
                    raw = own_shell_line(st)
                    if raw is None:
                        self.assertTrue(top[name], "%s / %s / %r inherits a default shell that the workflow does not declare" % key)
                        continue
                    problem = own_shell_refusal(raw)
                    self.assertIsNone(problem, "%s / %s / %r %s" % (key + (problem,)))

    def test_every_composite_action_run_step_calls_the_hang_shell(self):
        rows = composite_run_steps()
        self.assertTrue(rows, "no composite action run step under actions/, so the wiring proves nothing")
        for path, step, own in rows:
            with self.subTest(action=path, step=step):
                self.assertIsNotNone(own, "%s / %r has no shell: line" % (path, step))
                shell = own.strip("'\"")
                self.assertTrue(wrapped(shell, "bash"), "%s / %r has shell %r, which does not call %s" % (path, step, shell, WRAPPER))

    def test_a_python3_launcher_is_only_where_no_windows_runner_starts_it(self):
        # The control: a Windows job's python3 step with no copy and no guard is found, so the check is not a pass for every line.
        control = ("jobs:\n  win:\n    runs-on: windows-latest\n    steps:\n      - name: probe\n"
                   "        shell: python3 -I -c \"import runpy; runpy.run_path('bin/hang-shell', run_name='__main__')\" pwsh {0}\n        run: echo probe\n")
        self.assertEqual(python3_forms_windows_cannot_start(control), [("win", "probe")],
                         "the control job's python3 step with no copy and no guard is not found, so the check reads every line as fine")
        for name, text in self.texts.items():
            with self.subTest(workflow=name):
                self.assertEqual(python3_forms_windows_cannot_start(text), [],
                                 "%s: a step of a job that may run on Windows starts the hang shell with python3, which a Windows runner "
                                 "does not have, with no python3.exe copy before it and no runner.os guard" % name)

    def test_a_composite_python3_launcher_is_guarded_or_has_no_windows_caller(self):
        callers = {}
        for name, text in self.texts.items():
            for job in jobs_of(text):
                block = ws.job_block(text, job) or ""
                for folder in set(re.findall(r"uses:\s*[\"']?\S*actions/([\w.-]+)", block)):
                    callers.setdefault(folder, []).append((name, job, windows_capable(block)))
        rows = composite_python3_steps()
        self.assertTrue(rows, "no composite run step starts the hang shell with python3, so this case proves nothing about a composite")
        for folder, title, cond in rows:
            if cond is not None and NOT_WINDOWS.search(cond):
                continue
            with self.subTest(action=folder, step=title):
                windows = [(name, job) for name, job, win in callers.get(folder, []) if win]
                self.assertEqual(windows, [], "actions/%s / %r starts the hang shell with python3 with no runner.os guard, and %s calls it "
                                 "from a job that may run on Windows" % (folder, title, windows))


    def test_every_workflow_that_checks_out_stops_a_silent_git_transfer(self):
        # A `uses:` step has no hang shell, so git's own stop ends a stalled checkout fetch: the one limit, and the hang stop's one number.
        self.assertEqual(LOW_SPEED_LIMIT, 10, "the limit of the silence stop is %d byte(s) a second: a stuck server's keepalives are 1 byte "
                         "a second, so git ends it only by luck" % LOW_SPEED_LIMIT)
        names = [name for name, text in self.texts.items() if re.search(r"^[ \t-]*uses:[ \t]*[\"']?actions/checkout@", text, re.M)]
        self.assertIn("checks.yml", names, "the scan found no checkout in checks.yml, so it proves nothing")
        want = {"GIT_HTTP_LOW_SPEED_LIMIT": str(LOW_SPEED_LIMIT), "GIT_HTTP_LOW_SPEED_TIME": str(_nowindow.HANG_SECONDS_DEFAULT)}
        for name in names:
            with self.subTest(workflow=name):
                text = self.texts[name]
                block = re.search(r"^env:[ \t]*\n((?:(?:  .*|[ \t]*#.*)?\n)*)", text, re.M)
                lines = [ws.drop_comment(line).strip() for line in (block.group(1) if block else "").split("\n")]
                top = {key: value.strip().strip("'\"") for key, _, value in (line.partition(":") for line in lines) if key in want}
                self.assertEqual(top, want, "%s uses actions/checkout and its top-level env holds %r, not git's silence stop %r" % (name, top, want))
                for key, value in re.findall(r"^[ \t]+(GIT_HTTP_LOW_SPEED_\w+)[ \t]*:(.*)$", text, re.M):
                    self.assertEqual(ws.drop_comment(value).strip().strip("'\""), want.get(key), "%s sets %s again, to another value" % (name, key))
        for path, times in STOP_COPIES.items():
            with self.subTest(copy=path):
                found = [(key, ws.drop_comment(value).strip().strip("'\""))
                         for key, value in re.findall(r"^[ \t]+(GIT_HTTP_LOW_SPEED_\w+)[ \t]*:(.*)$", read(path), re.M)]
                self.assertEqual(sorted(found), sorted(list(want.items()) * times),
                                 "%s: a child copies these lines, and they differ from the workflows' %r, %d time(s)" % (path, want, times))


class GitSilenceStop(unittest.TestCase):
    """A pin of git's own behaviour, which the workflows' GIT_HTTP_LOW_SPEED_* lines rely on: a fetch over HTTP that stays under
    the limit for the set time ends by itself, and one that gets more runs on past that time. A server stuck behind upload-pack is
    not silent: it sends the 5-byte sideband keepalive every 5 s, 1 byte a second. No network: the server is local."""

    SECONDS = 2  # the silence these cases allow
    KEEPALIVE = b"0005\x01"  # an empty packet on sideband 1

    def git_env(self):
        child = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") and not k.lower().endswith("_proxy")}
        child.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", NO_PROXY="127.0.0.1",
                     GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        return child

    def source(self):
        """A bare repo with one commit on main, for the server's ref list."""
        folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        env = self.git_env()

        def git(*args, **kw):
            return subprocess.run(["git", "-C", folder, *args], env=env, check=True, capture_output=True, **kw).stdout

        git("init", "-q", "--bare")
        tree = git("mktree", input=b"").decode().strip()
        git("update-ref", "refs/heads/main", git("commit-tree", tree, "-m", "one").decode().strip())
        return folder

    def fetch(self, stop, every=None, packet=None, seconds=SECONDS):
        """A `git fetch` from a server that accepts it and sends nothing. With `every`, the server answers the ref list, then holds
        the pack and sends `packet` every `every` seconds. `stop`: the two variables are set, the time `seconds`. Returns (the
        running process, its stderr file)."""
        done = threading.Event()
        env = self.git_env()
        source = None if every is None else self.source()

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def answer(self, kind, *headers):
                self.send_response(200)
                self.send_header("Content-Type", "application/x-git-upload-pack-" + kind)
                for header in headers:
                    self.send_header(*header)
                self.end_headers()

            def do_GET(self):
                if every is None:
                    done.wait(HANG_CAP)
                    return
                refs = subprocess.run(["git", "upload-pack", "--stateless-rpc", "--advertise-refs", source], env=env,
                                      capture_output=True, check=True).stdout
                head = b"# service=git-upload-pack\n"
                body = b"%04x%s0000" % (len(head) + 4, head) + refs
                self.answer("advertisement", ("Content-Length", str(len(body))))
                self.wfile.write(body)

            def chunk(self, data):
                self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                self.wfile.flush()

            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                self.answer("result", ("Transfer-Encoding", "chunked"))
                try:
                    self.chunk(b"0008NAK\n")
                    while not done.wait(every):
                        self.chunk(packet)
                except OSError:
                    pass  # git is gone

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(done.set)
        folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        child = dict(env)
        if stop:
            child["GIT_HTTP_LOW_SPEED_LIMIT"] = str(LOW_SPEED_LIMIT)
            child["GIT_HTTP_LOW_SPEED_TIME"] = str(seconds)
        subprocess.run(["git", "init", "-q", folder], env=child, check=True)
        errors = open(os.path.join(folder, "stderr"), "w+b")
        self.addCleanup(errors.close)
        proc = subprocess.Popen(["git", "-C", folder, "-c", "protocol.version=0", "fetch",
                                 "http://127.0.0.1:%d/x.git" % server.server_address[1], "main"],
                                env=child, stdout=subprocess.DEVNULL, stderr=errors, start_new_session=True)
        self.addCleanup(self.end, proc)
        return proc, errors

    @staticmethod
    def end(proc):
        """Kill git and its HTTP helper, which is a child of its own."""
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        proc.wait()

    def still_runs(self, proc, seconds):
        try:
            proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            return True
        return False

    def said(self, errors):
        errors.seek(0)
        return errors.read().decode("utf-8", "replace")

    def assert_stopped(self, proc, errors, what):
        self.assertFalse(self.still_runs(proc, HANG_CAP), "%s still ran after %d s with a limit of %d byte(s) a second"
                         % (what, HANG_CAP, LOW_SPEED_LIMIT))
        self.assertNotEqual(proc.returncode, 0, self.said(errors))
        self.assertIn("Operation too slow", self.said(errors), "%s: the fetch ended for another reason" % what)

    def test_a_silent_transfer_ends_only_with_the_stop_set(self):
        control, _ = self.fetch(stop=False)
        proc, errors = self.fetch(stop=True)
        self.assert_stopped(proc, errors, "a silent fetch")
        self.assertTrue(self.still_runs(control, 2 * self.SECONDS), "a silent fetch with no stop ended by itself, so the stop proves nothing")

    def test_a_transfer_that_gets_only_keepalives_is_stopped(self):
        # The real rate is a keepalive every 5 s, 1 byte a second: a time of 3 s keeps the case short. A keepalive every second
        # (5 bytes a second) is between a limit of 1 and the limit, so it shows on every run which of the two the stop has.
        for case, every, seconds in (("a keepalive every 5 s", 5, 3), ("a keepalive every second", 1, self.SECONDS)):
            with self.subTest(case=case):
                proc, errors = self.fetch(stop=True, every=every, packet=self.KEEPALIVE, seconds=seconds)
                self.assert_stopped(proc, errors, "a fetch that got only " + case)

    def test_a_slow_server_that_sends_progress_is_not_stopped(self):
        line = b"\x02Counting objects: 1234\r"  # about 30 bytes a second: a living server, slow, above the limit
        proc, errors = self.fetch(stop=True, every=1, packet=b"%04x%s" % (len(line) + 4, line))
        self.assertTrue(self.still_runs(proc, 4 * self.SECONDS), "a fetch that got a progress line each second was stopped: %s" % self.said(errors))


class HangShellOnEveryRunner(unittest.TestCase):
    """bin/hang-shell with no shell name runs a script on the runner this runs on: bash -e on POSIX, pwsh on Windows (decision
    hang-stop). It has no skip on Windows: these are the behaviour cases the Windows leg of the draft run can run."""

    def test_a_script_runs_under_the_runner_shell_with_its_output_and_exit_code(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            script = os.path.join(d, "step.sh")
            with open(script, "w", encoding="utf-8", newline="\n") as f:
                f.write("echo hang-shell-out\nexit 3\n")
            r = subprocess.run([sys.executable, os.path.join(ROOT, WRAPPER), script], capture_output=True, text=True, timeout=RUN_CAP)
        self.assertIn("hang-shell-out", r.stdout, "the step's output did not come through the wrapper: rc=%s err=%s" % (r.returncode, r.stderr))
        self.assertEqual(r.returncode, 3, "the step's exit code did not come through the wrapper: stdout=%s err=%s" % (r.stdout, r.stderr))

    def test_a_step_that_only_repeats_a_line_is_stopped_with_a_hang_line(self):
        # Named failure: a step that prints one line every 0.5 s is never silent, so it runs to its end. The wrapper stops it at
        # 4 s with a HANG line that says the output only repeated. The step starts a Python loop, so bash and pwsh both run it.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            loop = os.path.join(d, "loop.py")
            with open(loop, "w", encoding="utf-8") as f:
                f.write("import time\nfor _ in range(60):\n    print('waiting', flush=True)\n    time.sleep(0.5)\nprint('END-MARK', flush=True)\n")
            script = os.path.join(d, "step.sh")
            call = "& " if os.name == "nt" else ""  # pwsh runs a quoted program path only behind `&`
            with open(script, "w", encoding="utf-8", newline="\n") as f:
                f.write('%s"%s" "%s"\n' % (call, sys.executable.replace("\\", "/"), loop.replace("\\", "/")))
            env = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_")}
            env["VERDICT_HANG_SECONDS"] = "4"  # repeats at most N / 2 apart, seen at wakes 1 s apart
            r = subprocess.run([sys.executable, os.path.join(ROOT, WRAPPER), script], capture_output=True, text=True, timeout=RUN_CAP, env=env)
        hang = [line for line in r.stdout.splitlines() if _nowindow.HANG_LINE.match(line)]
        self.assertEqual(len(hang), 1, "a step whose output only repeats was not stopped: " + r.stdout + r.stderr)
        self.assertIn("repeat", hang[0].split(" log=")[0], "the HANG line does not say the output only repeated: " + hang[0])
        self.assertEqual(r.returncode, _nowindow.HANG_EXIT, r.stdout)
        self.assertNotIn("\nEND-MARK", r.stdout, "the step ran to its end before the stop")


# The process the case kills: it starts the waiting step as the live-output case does, reports, and waits on it.
WAITING_OWNER = """
import sys
sys.path.insert(0, sys.argv[1])
import test_hang_shell as suite
proc = suite.HangShellBehaviour().start_waiting(sys.argv[2], sys.argv[3])
if proc.stdout.readline().strip() == b"first-line":
    print("waiting", flush=True)
proc.wait()
"""


def processes_in(folder):
    """The pids whose working folder is FOLDER (a real path): /proc where it is there, else lsof."""
    if os.name == "nt":
        raise unittest.SkipTest(WIN_SKIP)
    found = []
    if os.path.isdir("/proc/self"):
        for name in os.listdir("/proc"):
            try:
                if name.isdigit() and os.readlink("/proc/%s/cwd" % name) == folder:
                    found.append(int(name))
            except OSError:
                continue
        return found
    pid = None
    for line in subprocess.run(["lsof", "-d", "cwd", "-Fpn"], capture_output=True, text=True).stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line == "n" + folder:
            found.append(pid)
    return found


def end_processes_in(folder):
    """Kill what still runs in FOLDER, so a red run leaves no shell behind."""
    if os.name == "nt":
        return
    deadline = time.monotonic() + HANG_CAP
    while time.monotonic() < deadline:
        pids = processes_in(folder)
        if not pids:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


class HangShellBehaviour(unittest.TestCase):
    """The shell line the workflow declares, run on a script. Each case runs in its own folder in the run folder."""

    @classmethod
    def setUpClass(cls):
        if os.name == "nt":
            raise unittest.SkipTest(WIN_SKIP)

    def shell_line(self, script):
        """The argv that runs `script` the way the step runs it: the declared default, or the runner's bash when none is declared."""
        value = top_default_shell(read(os.path.join(".github", "workflows", "checks.yml")))
        if value is None:
            return ["bash", "--noprofile", "--norc", "-eo", "pipefail", script]
        return ["bash", "-c", value.replace("{0}", shlex.quote(script))]

    def start(self, folder, body, extra):
        script = os.path.join(folder, "step.sh")
        with open(script, "w", encoding="utf-8") as f:
            f.write(body)
        env = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_") and k != "GITHUB_ENV"}
        env["GITHUB_WORKSPACE"] = ROOT
        env.update(extra)
        return subprocess.Popen(self.shell_line(script), cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=True)

    def start_waiting(self, folder, release):
        """The step that prints a line, then loops until RELEASE exists. The loop also ends when this process is gone: the
        step has its own session, so a killed test run would otherwise leave it looping."""
        body = ("echo first-line\nwhile [ ! -e \"$RELEASE\" ] && kill -0 \"$OWNER\" 2>/dev/null; do sleep 0.05; done\n"
                "echo second-line\n")
        return self.start(folder, body, {"RELEASE": release, "OWNER": str(os.getpid())})

    def kill(self, proc):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()

    def test_exit_code_passes_through(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc = self.start(d, "echo before-exit\nexit 3\n", {})
            out, _ = proc.communicate(timeout=HANG_CAP)
            self.assertEqual(proc.returncode, 3, "the step exited %r, want its own 3: %r" % (proc.returncode, out))

    def test_a_mid_script_failure_fails_the_step_and_stops_the_script(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc = self.start(d, "echo one\nfalse\necho two\n", {})
            out, _ = proc.communicate(timeout=HANG_CAP)
            self.assertNotEqual(proc.returncode, 0, "a failed command in the middle of the script left the step green: %r" % out)
            self.assertNotIn(b"two", out, "the script ran on after its failed command: %r" % out)

    def test_output_is_live_before_the_script_ends(self):
        # The script prints a line, then waits for a release file this case creates only after it reads that line. A buffered
        # wrapper never shows the line, so the case fails at its cap, not at the end.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            release = os.path.join(d, "release")
            proc = self.start_waiting(d, release)
            lines = queue.Queue()

            def pump():
                for raw in iter(proc.stdout.readline, b""):
                    lines.put(raw)
                lines.put(None)  # the end of the pipe

            threading.Thread(target=pump, daemon=True).start()
            seen = []
            try:
                while True:
                    try:
                        raw = lines.get(timeout=HANG_CAP)
                    except queue.Empty:
                        self.kill(proc)
                        self.fail("the first line did not arrive within %d s before the script ended: output is not live (%r)" % (HANG_CAP, seen))
                    if raw is None:
                        self.fail("the script ended before its first line reached the output: %r" % seen)
                    seen.append(raw)
                    if raw.strip() == b"first-line":
                        break
                open(release, "w").close()
                while True:
                    raw = lines.get(timeout=HANG_CAP)
                    if raw is None:
                        break
                    seen.append(raw)
                proc.wait(timeout=HANG_CAP)
            finally:
                if proc.poll() is None:
                    self.kill(proc)
            self.assertEqual(proc.returncode, 0, "the step exited %r after its release: %r" % (proc.returncode, seen))
            self.assertIn(b"second-line", b"".join(seen), "the line after the release is missing: %r" % seen)

    def test_the_waiting_step_ends_when_its_test_process_is_killed(self):
        # SIGKILL runs no cleanup in the test process, and the step has its own session, so only the loop itself can end it.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, tempfile.TemporaryDirectory(dir=RUN_FOLDER) as temp:
            folder = os.path.realpath(d)
            owner = subprocess.Popen([sys.executable, "-c", WAITING_OWNER, HERE, d, os.path.join(d, "release")],
                                     cwd=temp, env=dict(os.environ, TMPDIR=temp), stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE)
            try:
                ready, _, _ = select.select([owner.stdout], [], [], HANG_CAP)
                self.assertTrue(ready, "the owner process reported no waiting step within %d s" % HANG_CAP)
                self.assertEqual(owner.stdout.readline().strip(), b"waiting", "the owner process never saw its step's first line")
                self.assertTrue(processes_in(folder), "no process has the case's folder while the step waits, so the check below proves nothing")
                owner.kill()
                owner.wait()
                deadline = time.monotonic() + HANG_CAP
                while processes_in(folder) and time.monotonic() < deadline:
                    threading.Event().wait(0.05)
                left = processes_in(folder)
                self.assertFalse(left, "%d process(es) still run in the case's folder %d s after its test process was killed: the "
                                       "waiting loop does not end with its owner" % (len(left), HANG_CAP))
            finally:
                owner.kill()
                owner.wait()
                owner.stdout.close()
                end_processes_in(folder)  # while the folder exists: a deleted one no longer matches

    def test_a_github_env_write_reaches_the_next_step(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            env_file = os.path.join(d, "github-env")
            open(env_file, "w").close()
            proc = self.start(d, "echo \"HANG_SHELL_PIN=yes\" >> \"$GITHUB_ENV\"\n", {"GITHUB_ENV": env_file})
            out, _ = proc.communicate(timeout=HANG_CAP)
            self.assertEqual(proc.returncode, 0, "the step exited %r: %r" % (proc.returncode, out))
            with open(env_file, encoding="utf-8") as f:
                self.assertIn("HANG_SHELL_PIN=yes", f.read(), "the step's GITHUB_ENV write did not reach the file the next step reads")

    def test_a_silent_step_is_stopped_with_a_hang_line(self):
        # Named failure: a step that prints one line, then goes silent, runs to its end (the sleep) under plain bash. The wrapper
        # stops it at 2 s with the HANG line and exit code 124, and the step after the sleep never runs.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc = self.start(d, "echo before-silence\nsleep 60\necho after-silence\n", {"VERDICT_HANG_SECONDS": HANG_SECONDS})
            try:
                out, _ = proc.communicate(timeout=HANG_CAP)
            except subprocess.TimeoutExpired:
                self.kill(proc)
                self.fail("the silent step was not stopped within %d s with VERDICT_HANG_SECONDS=%s: no hang stop wraps it" % (HANG_CAP, HANG_SECONDS))
            text = out.decode("utf-8", "replace")
            self.assertEqual(proc.returncode, _nowindow.HANG_EXIT, "the silent step exited %r, want the hang stop's %d" % (proc.returncode, _nowindow.HANG_EXIT))
            self.assertTrue(any(_nowindow.HANG_LINE.search(line) for line in text.splitlines()), "no HANG line for the stopped step: %r" % text)
            self.assertNotIn("after-silence", text, "the step ran on past the silence")


if __name__ == "__main__":
    unittest.main()
