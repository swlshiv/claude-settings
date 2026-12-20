#!/usr/bin/env python3
"""Cases for hooks/git_reads.py: the unattended git reads it starts switch off a credential prompt.

    python3 hooks/test_git_reads.py

A prompt switched off by GIT_TERMINAL_PROMPT=0 alone does not stop Git Credential Manager on Windows: a probe waited to its
25 s timeout. GCM_INTERACTIVE=never stops it at once. Each case patches the child start and reads the environment that child
was given, so no git runs and no network is used. Standard library only.
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_reads  # noqa: E402  the git reads under test (hooks/git_reads.py)


def finished(stdout=""):
    return subprocess.CompletedProcess(["git"], 0, stdout=stdout, stderr="")


class GitReadEnvCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        # A caller's value must not reach a case: the product has to set both itself.
        for key in ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE"):
            os.environ.pop(key, None)

    def child_env(self, read):
        """Runs `read` with the child start patched; -> the environment of the one git child it started."""
        with mock.patch.object(git_reads._nowindow, "run", return_value=finished("")) as run:
            read()
        self.assertTrue(run.called, "scope: the read started no git child")
        return run.call_args.kwargs.get("env") or {}

    def assert_prompt_off_and_gcm_never(self, env, what):
        self.assertEqual(env.get("GIT_TERMINAL_PROMPT"), "0", "scope: %s has no prompt switched off" % what)
        self.assertEqual(env.get("GCM_INTERACTIVE"), "never",
                         "%s can still open a Git Credential Manager window: GCM_INTERACTIVE is %r"
                         % (what, env.get("GCM_INTERACTIVE")))


class FetchRemoteEnvTest(GitReadEnvCase):
    def test_fetch_remote_child_sets_gcm_interactive_never(self):
        env = self.child_env(lambda: git_reads.fetch_remote(HERE, "origin"))
        self.assert_prompt_off_and_gcm_never(env, "the fetch's git child")


class LsRemoteHeadsEnvTest(GitReadEnvCase):
    def test_ls_remote_heads_child_sets_gcm_interactive_never(self):
        env = self.child_env(lambda: git_reads.ls_remote_heads(HERE, "origin"))
        self.assert_prompt_off_and_gcm_never(env, "the ls-remote git child")


if __name__ == "__main__":
    unittest.main()
