"""Pins for the hang-shell reader in lint/workflow_steps.py (decision hang-stop).

A `shell:` value runs a step under bin/hang-shell. The reader reads it as the shell the wrapper runs: the word before the
script argument `{0}`. A line with no word is the workflow's default shell. The wrapper counts as run only when a `-c` snippet
runs it as main (runs_the_wrapper), so a snippet that only names the path runs nothing. step_key reads a shell line through
shell_name, and job_block reads jobs only under `jobs:`.

Each case fails on a tree with no reader. A missing function fails its first assert, and that message names it.
"""
import unittest

import workflow_steps as ws  # the one home of the step parser

WRAPPER_RUN = "import runpy; runpy.run_path('bin/hang-shell', run_name='__main__')"

# Copies of two shell values from the hang-stop branch, which main does not hold yet: the shell line of one workflow step
# (checks.yml, the green head step) and of one composite action step (actions/claude-md-cites/action.yml, its first step).
# They are copied whole, so the reader is tested on the form the workflows and actions use, not on a sketch of it.
WORKFLOW_SHELL_LINE = '''python3 -I -c "import os,runpy,shutil,subprocess,sys; p=os.environ['GITHUB_WORKSPACE']+'/bin/hang-shell'; \
os.path.exists(p) and runpy.run_path(p,run_name='__main__'); print('::warning::bin/hang-shell is missing, this step has no hang stop',flush=True); \
s=sys.argv[-1]; h=sys.argv[-2]; q=chr(39); n=os.name=='nt'; n and shutil.copy(s,s+'.ps1'); \
sys.exit(subprocess.call(['powershell' if h=='powershell' else 'pwsh','-command','$ErrorActionPreference='+q+'stop'+q+'; . '+q+s+'.ps1'+q+'; exit $LASTEXITCODE'] \
if n else ['bash','--noprofile','--norc','-e','-o','pipefail',s] if h=='bash' else ['bash','-e',s]))" bash {0}'''
COMPOSITE_SHELL_LINE = '''python3 -I -c "import os,runpy,shutil,subprocess,sys; p=os.environ['GITHUB_ACTION_PATH']+'/../../bin/hang-shell'; \
os.path.exists(p) and runpy.run_path(p,run_name='__main__'); print('::warning::bin/hang-shell is missing, this step has no hang stop',flush=True); \
s=sys.argv[-1]; h=sys.argv[-2]; q=chr(39); n=os.name=='nt'; n and shutil.copy(s,s+'.ps1'); \
sys.exit(subprocess.call(['powershell' if h=='powershell' else 'pwsh','-command','$ErrorActionPreference='+q+'stop'+q+'; . '+q+s+'.ps1'+q+'; exit $LASTEXITCODE'] \
if n else ['bash','--noprofile','--norc','-e','-o','pipefail',s] if h=='bash' else ['bash','-e',s]))" bash {0}'''


def line(snippet, word=None):
    """A `shell:` value: `python3 -I -c` with the snippet in double quotes, the shell word if there is one, then `{0}`."""
    return 'python3 -I -c "%s"%s {0}' % (snippet, " " + word if word else "")


class ReaderCase(unittest.TestCase):
    """The base of the cases below. A reader function it names must exist, or the case fails with the name."""

    def reader(self, name):
        self.assertTrue(hasattr(ws, name), "lint/workflow_steps.py has no %s" % name)
        return getattr(ws, name)


class RunsTheWrapper(ReaderCase):
    def test_a_snippet_that_runs_the_wrapper_as_main_is_read(self):
        runs_the_wrapper = self.reader("runs_the_wrapper")
        for snippet in (
            WRAPPER_RUN,
            "import os,runpy; p=os.environ['X']+'/bin/hang-shell'; runpy.run_path(p,run_name='__main__')",
            "import os,runpy; os.path.exists('bin/hang-shell') and runpy.run_path('bin/hang-shell',run_name='__main__')",
        ):
            with self.subTest(snippet=snippet):
                self.assertTrue(runs_the_wrapper(snippet), "runs_the_wrapper reads a snippet that runs the wrapper as main as no run: %r" % snippet)

    def test_a_snippet_that_only_names_the_wrapper_is_no_run(self):
        runs_the_wrapper = self.reader("runs_the_wrapper")
        for snippet in (
            "print('bin/hang-shell')",
            "import runpy; runpy.run_path('bin/hang-shell')",
            "import runpy; runpy.run_path('bin/hang-shell', run_name='other')",
            "import runpy; runpy.run_path('other/tool', run_name='__main__')",
            "x = 'bin/hang-shell'",
            "'runpy.run_path(\"bin/hang-shell\", run_name=\"__main__\")'",
            "if 0: runpy.run_path('bin/hang-shell', run_name='__main__')",
        ):
            with self.subTest(snippet=snippet):
                self.assertFalse(runs_the_wrapper(snippet), "runs_the_wrapper reads a snippet that only names the wrapper as a run: %r" % snippet)


class HangShellLine(ReaderCase):
    def test_a_line_is_matched_only_when_its_snippet_runs_the_wrapper(self):
        hang_shell_line = self.reader("hang_shell_line")
        for value, word in ((line(WRAPPER_RUN), None), (line(WRAPPER_RUN, "pwsh"), "pwsh")):
            with self.subTest(value=value):
                m = hang_shell_line(value)
                self.assertIsNotNone(m, "hang_shell_line does not match a wrapped shell line: %r" % value)
                self.assertEqual(m.group(2), word, "hang_shell_line reads the shell word of %r as %r, want %r" % (value, m.group(2), word))
        for value in (
            line("print('bin/hang-shell')"),
            'python3 -I -c "import runpy" bin/hang-shell {0}',
            'python3 -I bin/hang-shell {0}',
            'bash bin/hang-shell {0}',
            "bash",
            "",
            None,
        ):
            with self.subTest(value=value):
                self.assertIsNone(hang_shell_line(value), "hang_shell_line matches a value that does not run the wrapper: %r" % (value,))


class ShellName(ReaderCase):
    def test_shell_name_reads_a_wrapped_line_as_the_shell_it_wraps(self):
        shell_name = self.reader("shell_name")
        for value, want in (
            (line(WRAPPER_RUN, "pwsh"), "pwsh"),
            (line(WRAPPER_RUN, "powershell"), "powershell"),
            (line(WRAPPER_RUN, "bash"), "bash"),
            (line(WRAPPER_RUN), line(WRAPPER_RUN)),
            ("bash", "bash"),
            (None, None),
        ):
            with self.subTest(value=value):
                self.assertEqual(shell_name(value), want, "shell_name(%r) is not %r: a wrapped line reads as the shell it wraps" % (value, want))


class IsHangShellDefault(ReaderCase):
    def test_a_wrapped_line_with_no_shell_word_is_the_default(self):
        is_hang_shell_default = self.reader("is_hang_shell_default")
        for value, want in (
            (line(WRAPPER_RUN), True),
            (line(WRAPPER_RUN, "pwsh"), False),
            (line("print('bin/hang-shell')"), False),
            ("bash", False),
            (None, False),
        ):
            with self.subTest(value=value):
                self.assertEqual(is_hang_shell_default(value), want, "is_hang_shell_default(%r) is not %r: only a wrapped line with no shell word is the default" % (value, want))


class StepKeyShell(ReaderCase):
    def test_step_key_reads_a_shell_line_through_shell_name(self):
        for value, want in (
            (line(WRAPPER_RUN, "pwsh"), "pwsh"),
            ("bash", "bash"),
            (line(WRAPPER_RUN), line(WRAPPER_RUN)),
        ):
            step = "      - name: Probe\n        shell: %s\n        run: echo probe\n" % value
            with self.subTest(value=value):
                got = ws.step_key(step, "shell")
                self.assertEqual(got, want, "step_key(shell) reads %r as %r, want %r: step_key does not read a shell line through shell_name" % (value, got, want))


class JobBlockUnderJobs(ReaderCase):
    def test_job_block_reads_only_the_jobs_under_the_jobs_key(self):
        text = ("name: fixture\non: push\ndefaults:\n  run:\n    shell: %s\njobs:\n  checks:\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - run: echo hi\n") % line(WRAPPER_RUN, "bash")
        self.assertIsNone(ws.job_block(text, "run"), "job_block reads the top-level defaults `  run:` line as a job: it must read only under `jobs:`")
        self.assertIn("runs-on", ws.job_block(text, "checks") or "", "job_block does not read the checks job under `jobs:`")
        plain = "  checks:\n    runs-on: ubuntu-latest\n"
        self.assertIn("runs-on", ws.job_block(plain, "checks") or "", "job_block reads a text with no `jobs:` line as no jobs: it must read the whole text")


class FormsOnTheBranch(ReaderCase):
    def test_each_form_is_a_hang_shell_line_that_wraps_bash(self):
        hang_shell_line = self.reader("hang_shell_line")
        is_hang_shell_default = self.reader("is_hang_shell_default")
        shell_name = self.reader("shell_name")
        for form, value in (
            ("a workflow step, checks.yml's green head step", WORKFLOW_SHELL_LINE),
            ("a composite action step, actions/claude-md-cites", COMPOSITE_SHELL_LINE),
        ):
            with self.subTest(form=form):
                self.assertIsNotNone(hang_shell_line(value), "%s: its shell line is not matched as a hang-shell line" % form)
                self.assertFalse(is_hang_shell_default(value), "%s: its shell line is read as the default, but it names bash" % form)
                self.assertEqual(shell_name(value), "bash", "%s: its shell line is not read as bash" % form)

def one_job(cond, name):
    """A workflow of one job `j` with one suite step called `name`, with the if: `cond` (None for no if:)."""
    guard = "        if: ${{ %s }}\n" % cond if cond else ""
    return ("on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - name: %s\n%s        run: python3 test_a.py\n"
            % (name, guard))


class TouchedStepFlags(ReaderCase):
    """touched_step_flags(old, new, flags, event) -> the names of the off flags of `flags` to turn on for the steps that differ."""

    FLAGS = {"code": "true", "guard": "false", "shoot": "false"}

    def flags_of(self, old, new):
        return set(self.reader("touched_step_flags")(old, new, dict(self.FLAGS), "merge_group"))

    def test_a_touched_step_that_already_starts_adds_no_flag(self):
        either = "needs.scope.outputs.code == 'true' || needs.scope.outputs.guard == 'true'"
        for label, cond in (("no if", None), ("an if that code satisfies", either)):
            with self.subTest(step=label):
                self.assertEqual(self.flags_of(one_job(cond, "a"), one_job(cond, "b")), set(), "a step that starts already needs no flag")
        guard = "needs.scope.outputs.guard == 'true'"
        self.assertEqual(self.flags_of(one_job(guard, "a"), one_job(guard, "b")), {"guard"}, "control: a step only guard starts needs guard")


if __name__ == "__main__":
    unittest.main()
