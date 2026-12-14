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
import os
import queue
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
import _nowindow  # noqa: E402  the hang stop's exit code and its HANG line (hooks/_nowindow.py)
import workflow_steps as ws  # noqa: E402  the one home of the step parser

RUN_FOLDER = _test_temp.run_folder()
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")
ACTIONS = os.path.join(ROOT, "actions")
WRAPPER = "bin/hang-shell"
SHELL_NAMES = ("bash", "pwsh", "powershell")
# A step that must run before actions/checkout cannot reach the wrapper, which is in the checkout. Each such step is named here with
# its reason. None today: every run step of every workflow runs after its job's checkout.
PRE_CHECKOUT_EXCEPTIONS = {}
HANG_CAP = 30  # a silent step is stopped at 2 s; 30 s sits well above that and well below a run that is never stopped
HANG_SECONDS = "2"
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
        self.assertIsNone(own_shell_refusal('python3 -I -c "import runpy; runpy.run_path(\'bin/hang-shell\')" pwsh {0}'),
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
            proc = self.start(d, "echo first-line\nwhile [ ! -e \"$RELEASE\" ]; do sleep 0.05; done\necho second-line\n", {"RELEASE": release})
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
