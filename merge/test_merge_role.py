#!/usr/bin/env python3
"""Merge role cases of the merge tool (decision merge-split-by-family): the role a session holds, the proof of it, the merges each role may
run, and the lane's own pull request, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_role.py
One class: python3 merge/test_merge_role.py MergeRoleCheck

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. setUpModule stands in what test_merge's own setUpModule stands in, so a case here cannot start
`claude -p` and the ready checks read no live CPU load or disk.
"""
import ast
import io
import json
import os
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import cpu_wait, disk_floor, merge  # noqa: E402


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class MergeRoleCheck(tm.CloudSession):
    """A cloud session's `merge <pr> --confirm` runs only when the session's merge role is one the merge tool accepts: a lane's role record, or a standing hat's lease (merge/merge.py MERGE_ROLES; decision session-tiers).
    The role file is <config dir>/state/merge-role.json, {"session": <session id>, "role": <tier>}, written by `merge --role <tier>`.
    The role check refuses before any host read and before the lock. Preview, --unlock and a run outside the cloud are not checked."""

    def assert_refused(self, **env):
        """`merge 7 --confirm` stopped at the role check: rc 1, a line on stderr, no host read, no lock or push, no crash."""
        refs, reads = self.refs(), len(self.host.pr_calls)
        rc, out, err = self.run_main("7", "--confirm", **env)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(len(self.host.pr_calls), reads, "the run read the host before the role check refused")
        self.assertEqual(self.refs(), refs, "the run took the lock or pushed before the role check refused")
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        self.assertNotIn("--confirm", err)
        self.assertNotIn("Traceback", err)
        return err

    # ---- the constants and the reader
    # Ruling own-eliminate-batch-runner: no batch runner role. Ruling own-lanes-merge-claude-settings-prs (owner, 11:12 CST Nov 15, 2026) adds `lane`,
    # for its own pull request only. Ruling own-tiny-fixes-b adds `standing`, the one tier a coordinator, triage or consultant records to merge its own pull request.
    # The coordinator and the triage hold no merge role of their own; they record standing.
    def test_the_merge_roles_are_the_lane_and_standing(self):
        self.assertEqual(set(merge.MERGE_ROLES), {"lane", "standing"})

    def test_the_role_path_is_the_state_file_under_the_config_dir(self):
        with self.cloud():
            self.assertEqual(os.path.normpath(os.fspath(merge.role_path())), os.path.normpath(self.role_file))

    def test_the_role_path_falls_back_to_the_claude_folder_in_the_home_folder(self):
        want = os.path.normpath(os.path.join(os.path.expanduser("~"), ".claude", "state", "merge-role.json"))
        for config in (None, ""):
            with self.subTest(config=config), self.cloud(CLAUDE_CONFIG_DIR=config):
                self.assertEqual(os.path.normpath(os.fspath(merge.role_path())), want)

    def test_the_reader_gives_the_role_of_this_session(self):
        # ruling 992a: a cloud session's role is the lease it holds. No role file is written here, so the file cannot answer for it.
        self.take_lease("coordinator")
        with self.cloud():
            self.assertEqual(merge.read_merge_role(self.co), "standing")

    def test_a_batch_runner_lease_gives_no_role(self):
        # ruling own-eliminate-batch-runner: lease/batch-runner is no merge right
        self.take_lease("batch-runner")
        with self.cloud():
            self.assertIsNone(merge.read_merge_role(self.co), "a held batch-runner lease still gives a merge role")

    def test_a_role_file_alone_gives_no_batch_runner_role(self):
        # ruling 992a: the file names batch-runner, but no lease holds it, so the cloud reader gives no role
        self.put_role("batch-runner")
        with self.cloud():
            self.assertIsNone(merge.read_merge_role(self.co))

    def test_a_lease_under_the_raw_remote_id_gives_no_role(self):
        # control, green on the old code: hooks/lease.py holder_id maps cse_<x> to session_<x>, the holder a take writes. The raw cse_<x> holds nothing.
        self.take_lease("coordinator", holder=tm.ROLE_SESSION)
        with self.cloud():
            self.assertIsNone(merge.read_merge_role(self.co))

    def test_the_reader_gives_no_role_for_a_recorded_coordinator(self):
        # decision session-tiers: a coordinator record is no merge role, so the reader gives None
        with self.cloud():
            self.put_role("coordinator")
            self.assertIsNone(merge.read_merge_role(self.co))

    def test_the_reader_gives_none_for_a_missing_malformed_or_unreadable_file(self):
        with self.cloud():
            self.assertIsNone(merge.read_merge_role(self.co))  # no file
            self.put_bytes(b'{"session": ')
            self.assertIsNone(merge.read_merge_role(self.co))
            os.remove(self.role_file)
            os.makedirs(self.role_file)  # a folder at the path: open() fails on every platform, as for an unreadable file (chmod proves nothing as root)
            self.assertIsNone(merge.read_merge_role(self.co))

    # ---- the role check refuses
    def test_no_role_file_refuses_before_any_host_read_or_lock(self):
        self.assert_refused()

    def test_an_empty_role_file_refuses(self):
        self.put_bytes(b"")
        self.assert_refused()

    def test_malformed_json_refuses(self):
        self.put_bytes(b'{"session": "' + tm.ROLE_SESSION.encode() + b'", "role": ')
        self.assert_refused()

    def test_bytes_that_are_no_text_refuse(self):
        self.put_bytes(b"\xff\xfe\x00{")
        self.assert_refused()

    def test_a_folder_at_the_role_path_refuses(self):
        os.makedirs(self.role_file)
        self.assert_refused()

    def test_json_that_is_no_object_refuses(self):
        for raw in ("[]", '"coordinator"', "null", "7", '["coordinator"]'):
            with self.subTest(raw=raw):
                self.put_bytes(raw.encode())
                self.assert_refused()

    def test_an_object_with_no_role_or_no_session_refuses(self):
        for data in ({"session": tm.ROLE_SESSION}, {"role": "coordinator"}, {}):
            with self.subTest(data=data):
                self.put_bytes(json.dumps(data).encode())
                self.assert_refused()

    def test_a_role_outside_the_merge_set_refuses(self):
        # lane and triage are real tiers. The rest are near misses and values of the wrong type (a list is unhashable: a set lookup would crash).
        for role in ("lane", "triage", "", "solo", "Coordinator", "coordinator ", "batch_runner", "batch-runner\n", None, ["coordinator"], {"role": "coordinator"}, 1):
            with self.subTest(role=role):
                self.put_role(role)
                self.assert_refused()

    # the lane role is the one a file records, so the refusal is for the other session
    def test_a_role_recorded_for_another_session_refuses(self):
        self.put_role("lane", session="cse_another_session", step="feat")
        self.assert_refused()

    def test_no_session_id_in_the_environment_refuses(self):
        # The last three pair an absent or empty id with an equal-looking recorded one: absent never equals absent.
        for session, recorded in ((None, tm.ROLE_SESSION), ("", ""), (None, None), (None, "")):
            with self.subTest(session=session, recorded=recorded):
                # the lane role is the one a file records, so the refusal is for the missing session id
                self.put_role("lane", session=recorded, step="feat")
                self.assert_refused(CLAUDE_CODE_REMOTE_SESSION_ID=session)

    def test_the_refusal_goes_to_stderr_and_hands_the_pr_to_the_batch_runner(self):
        # The review log lives on the PR, and the session leaves the merge to its starter or a local session (ruling own-eliminate-batch-runner).
        # So the refusal names both steps, and says to send that session the pull request number and head commit.
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, out + err)
        self.assertRegex(err, r"(?i)review record")
        with self.subTest("says who merges"):
            self.assertIn(merge.LEAVE_THE_MERGE, err, "the --confirm refusal does not say who merges")
        with self.subTest("says what to send that session"):
            self.assertRegex(err, r"(?i)\bsend\b[^.]*pull request number[^.]*head commit", "the --confirm refusal does not say to send the number and head commit")
        with self.subTest("no batch runner"):
            self.assertNotRegex(err, r"(?i)batch[ -]runner", "the --confirm refusal names the removed role")
        self.assertNotRegex(out, r"(?i)batch[ -]runner")  # stdout carries no part of the refusal
        # git-remedy-never-names-target: the text never names the command it refused
        self.assertNotIn("--confirm", err)
        self.assertNotRegex(err, r"\bmerge\s+[<\d]")
        # A session without a role must not learn which role to claim.
        self.assertNotIn("coordinator", err.lower())
        self.assertNotIn("batch-runner", err.lower())
        self.assertNotIn("standing", err.lower())  # ruling own-tiny-fixes-b: the tier word is no hint either

    def test_the_confirm_refusal_names_the_lane_lint_step(self):
        err = self.assert_refused()
        self.assertIn("merge --lane-lint", err, "the --confirm refusal does not name merge --lane-lint")
        tm.assert_shared_proof_wording(self, err)

    # ---- the role check lets through
    # decision session-tiers: a role record that names coordinator proves nothing, since a coordinator's merge right is its hat lease (ruling own-tiny-fixes-b)
    def test_a_coordinator_session_is_refused_at_confirm(self):
        self.put_role("coordinator")
        self.assert_refused()

    def assert_named_confirm_refused(self):
        """A confirm with its head, refused at the role check (rule 992a): rc 1, a line on stderr, no merge, no claim or push."""
        refs = self.refs()
        rc, out, err = self.named_confirm()
        self.assertEqual(rc, 1, out + err)
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        self.assertNotIn("Traceback", err)
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.refs(), refs, "the refused run took the lock or pushed")

    # ruling 992a (owner, 22:16 CST Dec 5, 2026): a cloud session's role is the lease lease/<hat> it holds, read where a local session's is
    def test_a_batch_runner_lease_no_longer_merges(self):
        self.take_lease("batch-runner")  # ruling own-eliminate-batch-runner: the lease proves nothing now
        self.assert_named_confirm_refused()

    def test_a_standing_confirm_reads_its_hat_lease_and_the_pull_requests_once_a_run_and_starts_at_most_five_git_processes(self):
        # Cost pin, decision lease: each merge.main run reads the hat lease once (at most 4 git starts: ls-remote, the
        # fetch and its retry, the log) and the pull request's lease once (one ls-remote while there is none). A two-step confirm is two
        # runs. Scope first: the run must read the hat lease at all (P7).
        self.take_lease("coordinator")
        names, starts, (rc, out, err) = self.count_named_lease_reads(self.named_confirm)
        runs = len(self.run_texts)
        self.assertIn("coordinator", names, "scope: the confirm read no hat lease, so it was proved some other way: " + out + err)
        self.assertEqual(sorted(names), ["coordinator"] * runs + ["pr-7"] * runs, "want each of the two leases read once in each of %d runs" % runs)
        self.assertLessEqual(starts, 5 * runs, "the lease reads started %d git processes, want at most 5 per run" % starts)
        self.assertEqual(rc, 0, out + err)

    def test_a_role_file_alone_refuses_a_named_confirm(self):
        # ruling 992a: a file that names standing, with no lease held, proves nothing (the file was the proof before the lease)
        self.put_role("standing")
        self.assert_named_confirm_refused()

    def test_a_given_back_lease_refuses_the_confirm_though_the_file_names_standing(self):
        # F7, lease.md Known gap: a standing session that gives its lease back still confirms from its file. The next confirm refuses.
        self.put_role("standing")
        self.take_lease("coordinator", given=True)
        self.assert_named_confirm_refused()

    def test_a_lifted_lease_refuses_the_confirm_though_the_file_names_standing(self):
        self.put_role("standing")
        self.take_lease("coordinator", lifted=True)
        self.assert_named_confirm_refused()

    def test_another_sessions_lease_refuses_the_confirm_though_the_file_names_standing(self):
        self.put_role("standing")
        self.take_lease("coordinator", holder="session_another_session")
        self.assert_named_confirm_refused()

    def test_the_raw_remote_id_as_lease_holder_refuses_the_confirm(self):
        # hooks/lease.py holder_id: a lease held under cse_<x> is no proof. The holder is session_<x>, the id the take of a cloud session writes.
        self.put_role("standing")
        self.take_lease("coordinator", holder=tm.ROLE_SESSION)
        self.assert_named_confirm_refused()

    # ---- not checked: these pass before the role check exists, and stop a check that is too wide
    def test_a_preview_in_the_cloud_needs_no_role(self):
        for role in (None, "lane"):
            with self.subTest(role=role):
                if role:
                    self.put_role(role)
                reads = len(self.host.pr_calls)
                rc, out, err = self.run_main("7")
                self.assertEqual(rc, 0, out + err)
                self.assertIn("PREVIEW", out)
                self.assertGreater(len(self.host.pr_calls), reads)

    def test_unlock_in_the_cloud_needs_no_role(self):
        sha = tm.sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "unreadable, not ours")
        tm.sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")
        rc, out, err = self.run_main("--unlock")
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.host.pr_calls, [])

    def test_a_confirm_outside_the_cloud_needs_no_role(self):
        # Only the exact value "true" is cloud, as in default_lock and install.sh.
        for remote in (None, "", "false", "1", "TRUE"):
            with self.subTest(remote=remote):
                self.assert_reaches_host("7", "--confirm", CLAUDE_CODE_REMOTE=remote)

    # ---- the writer: merge --role <tier>
    # ruling 992a: a batch runner's role is its lease, so the writer records the lane tier only. Its refusal writes no file and reads no host.
    def test_role_refuses_the_batch_runner_session_role_and_writes_no_file(self):
        self.assertEqual(self.role_files(), {})
        self.assert_writer_refused("--role", "batch-runner")
        self.assertEqual(self.host.pr_calls, [])  # the writer reads no host

    # decision session-tiers: the writer refuses the coordinator tier as it refuses any non-merge tier, and names no tier
    def test_role_refuses_the_coordinator_tier_and_names_no_tier(self):
        rc, out, err = self.run_main("--role", "coordinator")
        self.assertNotEqual(rc, 0, out + err)
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        for name in ("coordinator", "batch-runner", "standing"):
            self.assertNotIn(name, err.lower())
        self.assertEqual(self.role_files(), {}, "the refused call wrote a role file")

    def test_role_refuses_the_batch_runner_session_role_and_leaves_an_earlier_session_record(self):
        # ruling 992a: the writer records no batch-runner role, so an earlier session's record stays as it was
        self.put_role("batch-runner", session="cse_an_earlier_session")
        self.assert_writer_refused("--role", "batch-runner")
        self.assertEqual(self.read_role_file(), ("cse_an_earlier_session", "batch-runner"))

    def test_a_role_file_the_writer_used_to_leave_no_longer_passes_the_check(self):
        # ruling 992a: the batch-runner role file the writer used to record is no proof; the lease is (see test_a_batch_runner_session_merges)
        self.put_role("batch-runner")
        self.assert_named_confirm_refused()

    def test_role_refuses_every_session_role_but_the_lane_and_writes_nothing(self):
        # ruling 992a: the writer records the lane tier only. A lane with no step is refused too (test_role_lane_with_no_step...).
        for session_role in ("lane", "triage", "", "solo", "Coordinator", "coordinator ", "batch_runner", "batch-runner", "standing"):
            with self.subTest(session_role=session_role):
                self.assert_writer_refused("--role", session_role)
                self.assertEqual(self.role_files(), {})

    def test_the_refusal_of_a_tier_outside_the_merge_set_does_not_list_the_valid_tiers(self):
        # A lane that asks for a tier must not learn the tier that passes. The tiers below hold neither word, so an echo of the
        # argument cannot make the assertion fail by itself.
        for tier in ("lane", "triage", "", "solo"):
            with self.subTest(tier=tier):
                rc, out, err = self.run_main("--role", tier)
                self.assertNotEqual(rc, 0, out + err)
                self.assertTrue(err.strip(), "the refusal said nothing on stderr")
                for named in ("coordinator", "batch-runner", "standing"):  # standing is a tier word too: a refusal names none (ruling own-tiny-fixes-b)
                    self.assertNotIn(named, err)

    def test_the_role_refusal_names_the_lane_lint_step(self):
        err = self.assert_writer_refused("--role", "lane")
        self.assertIn("merge --lane-lint", err, "the --role refusal does not name merge --lane-lint")
        tm.assert_shared_proof_wording(self, err)
        self.assertNotIn("--confirm", err, "the --role refusal names the confirm flag")
        with self.subTest("says who merges"):
            self.assertIn(merge.LEAVE_THE_MERGE, err, "the --role refusal does not say who merges")
        with self.subTest("no batch runner"):
            self.assertNotRegex(err, r"(?i)batch[ -]runner", "the --role refusal names the removed role")

    def test_a_refused_role_leaves_an_earlier_role_file_as_it_was(self):
        self.put_role("lane", step="feat")  # the lane tier is the one the writer records, so the earlier record it must leave alone is a lane's
        self.assert_writer_refused("--role", "lane")
        with self.cloud():
            self.assertTrue(hasattr(merge, "lane_role_record"),
                            "merge/merge.py defines no lane_role_record(): the lane role file has no one reader of its step")
            self.assertEqual(merge.lane_role_record(), {"role": "lane", "step": "feat"})

    # Ruling own-998-b-lane-branch-proof: the lane role file is read in one place, lane_role_record(), which takes no argument and
    # returns {"role": "lane", "step": <step>} for this session's lane file, or None. The guard reads the step from it on a confirm.
    def test_the_lane_role_record_gives_the_step_of_this_sessions_lane_file(self):
        self.put_role("lane", step="feat")
        with self.cloud():
            self.assertTrue(hasattr(merge, "lane_role_record"),
                            "merge/merge.py defines no lane_role_record(): the lane role file has no one reader of its step")
            self.assertEqual(merge.lane_role_record(), {"role": "lane", "step": "feat"})

    def test_the_lane_role_record_is_none_with_no_lane_file(self):
        with self.cloud():
            self.assertTrue(hasattr(merge, "lane_role_record"),
                            "merge/merge.py defines no lane_role_record(): the lane role file has no one reader of its step")
            self.assertIsNone(merge.lane_role_record())

    def test_role_refuses_outside_the_cloud_and_writes_nothing(self):
        for remote in (None, "", "false", "1", "TRUE"):
            with self.subTest(remote=remote):
                self.assert_writer_refused("--role", "batch-runner", CLAUDE_CODE_REMOTE=remote)
                self.assertEqual(self.role_files(), {})

    def test_role_refuses_with_no_session_id_and_writes_nothing(self):
        for session in (None, ""):
            with self.subTest(session=session):
                self.assert_writer_refused("--role", "batch-runner", CLAUDE_CODE_REMOTE_SESSION_ID=session)
                self.assertEqual(self.role_files(), {})

    def test_role_with_a_pr_number_or_confirm_is_a_usage_error(self):
        for argv in (("--role", "batch-runner", "7"), ("7", "--role", "batch-runner"), ("--role", "batch-runner", "--confirm"),
                     ("--confirm", "--role", "batch-runner")):
            with self.subTest(argv=argv):
                self.assert_writer_refused(*argv, rc_is=2)  # 2 is argparse's usage-error code, as p.error gives today
                self.assertEqual(self.role_files(), {})
                self.assertEqual(self.host.pr_calls, [])


CARRIED_BODY = tm.OTHER_PR_BODY + "Carried by: " + tm.OWN_SESSION_LINK + "\n"  # another session's pull request, carried here by a line that names this session (owner pick a, standing-merges-stragglers)
CARRIED_ELSEWHERE_BODY = tm.OTHER_PR_BODY + "Carried by: https://claude.ai/code/session_third_session\n"  # the same, with the carry line naming a third session
BARE_MENTION_BODY = "Small edit, raised in " + tm.OWN_SESSION_LINK + ".\n\nhttps://claude.ai/code/session_another_session\n"  # this session's link named in the text, with no carry line; the closing link is another session's
DESKTOP_ID = "local_11111111-2222-3333-4444-555555555555"        # a desktop session's CLAUDE_CODE_HOST_SESSION_ID: fixed digits, never the runner's own
DESKTOP_OTHER_ID = "local_66666666-7777-8888-9999-aaaaaaaaaaaa"   # another desktop session's id


class OwnSessionLinkReads(unittest.TestCase):
    """The one reader of a pull request body's session line is hooks/own_session.py (own_session_link), and merge.py imports it. A cloud
    session names itself by its session_<x> URL. A desktop session with no cloud id names itself by a `Session: <local id>` line, the
    plain id, not a URL. With both ids set, the cloud id decides. Ruling of 20:48 CST Dec 13 2026: every pull request names its session."""

    def link_with(self, body, env):
        """merge.own_session_link(body) with the session variables set to `env` (None unsets one) and the cloud and desktop ids unset otherwise."""
        values = {"CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": None, **env}
        with unittest.mock.patch.dict(os.environ):
            for name, value in values.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            return merge.own_session_link(body)

    def test_the_session_link_reader_has_one_home_in_the_own_session_module(self):
        import own_session  # hooks/own_session.py, on sys.path from merge.py's import
        home = getattr(own_session, "own_session_link", None)
        self.assertIsNotNone(home, "hooks/own_session.py holds no own_session_link, so the session link has no one home there")
        self.assertIs(merge.own_session_link, home, "merge.py's own_session_link is a second copy, not the one in hooks/own_session.py")

    def test_a_desktop_session_with_no_cloud_id_is_named_by_its_plain_local_line(self):
        import own_session
        import re
        self.assertIsNotNone(re.fullmatch(own_session._LOCAL_ID, DESKTOP_ID), "the case's id is not the local id shape the rule reads")
        body = "Summary of the change.\n\nSession: " + DESKTOP_ID + "\n"
        self.assertTrue(self.link_with(body, {"CLAUDE_CODE_HOST_SESSION_ID": DESKTOP_ID}),
                        "a body with this desktop session's Session line does not name the session")

    def test_another_desktop_sessions_line_does_not_name_this_one(self):
        body = "Summary of the change.\n\nSession: " + DESKTOP_OTHER_ID + "\n"
        self.assertFalse(self.link_with(body, {"CLAUDE_CODE_HOST_SESSION_ID": DESKTOP_ID}),
                         "another desktop session's Session line names this session")

    def test_with_both_ids_set_the_cloud_id_decides(self):
        both = {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_x", "CLAUDE_CODE_HOST_SESSION_ID": DESKTOP_ID}
        self.assertFalse(self.link_with("Summary.\n\nSession: " + DESKTOP_ID + "\n", both),
                         "the desktop line named the session while a cloud id is set")
        self.assertTrue(self.link_with("Summary.\n\nhttps://claude.ai/code/session_x\n", both),
                        "the cloud line did not name the session while both ids are set")


class StandingMergeRole(tm.CloudSession):
    """Ruling own-tiny-fixes-b: a standing session (a coordinator, a triage or a consultant, decision session-tiers)
    records the `standing` merge role and merges a pull request through the merge tool, on green. The gate sits after the pull request
    read and before the lock or any claim. The gate reads a session link for a draft alone, which must be this session's own: a standing
    session may merge any ready pull request, whichever session opened it (owner, 13:01 CST Dec 17, 2026, "any PR, correct."; owner,
    18:15 CST Dec 19, 2026, "ya ok sg fix"). CI is green. A
    docs-only pull request with no guard path needs no record. Any other pull request needs one passing reviewer record on the live head,
    whatever its model (owner, pick A). No pull request is bounded by line or file counts. The batch runner is not judged by this gate.
    A refusal names no tier word and no command."""

    def own_pr(self, changed, body=tm.OWN_PR_BODY):
        """Make pull request 7 a case's pull request: its body is `body`, its files are `changed`, and this session holds its standing lease
        (ruling own-1009-b-lease-by-hand: the roster's standing file is no proof of the role)."""
        self.host.body = body
        self.host.changed = list(changed)
        self.take_lease("coordinator")

    def standing_confirm(self):
        """`merge 7 --confirm --head <live head>` as this cloud session. The head is named, as a standing merge names it (decision auto-mode-owner-acts)."""
        self.assert_reads_standing()
        return self.run_main("7", "--confirm", "--head", self.head())

    def assert_standing_refused(self):
        """`merge 7 --confirm` as a standing session is refused: rc 1, one line on stderr that names no tier word and no command, no traceback,
        no claim, no lock and no merge. Returns the stderr text."""
        refs = self.refs()
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 1, out + err)
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        self.assertNotIn("Traceback", err)
        self.assertNotIn("standing", err.lower(), "the refusal names the tier word")
        self.assertNotIn("--confirm", err)
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.refs(), refs, "the refused run took the lock or pushed a claim")
        return err

    def assert_standing_merges(self, changed, body):
        """The gate lets `body` through: the case's pull request is this session's own (own_pr), `changed` holds a code path, and one passing
        reviewer record on the live head is served. The case commits its files first."""
        self.assert_passing_record(body, changed)
        self.assert_standing_merge_served(body)

    def assert_standing_merge_served(self, body):
        """Serve `body` as pull request 7's record, then `merge 7 --confirm --head <live head>` as a standing session must merge. A refusal
        fails by its own line: stderr's first line can be a stamp warning, and the refusal is the last line."""
        self.scripted_records(body)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, (err.strip().splitlines() or [out])[-1])
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- the writer and the reader: standing is a merge role, recorded like the batch runner's
    # ruling 992a: the standing role is the lease a standing session holds, so the writer refuses the standing tier and writes nothing
    def test_a_standing_writer_call_is_refused_and_writes_no_file(self):
        self.assert_writer_refused("--role", "standing")
        self.assertEqual(self.role_files(), {})
        self.assertEqual(self.host.pr_calls, [])  # the writer reads no host

    def test_a_coordinator_lease_with_no_role_file_merges_an_own_pull_request(self):
        # ruling 992a (and own-993-a-standing-leases): a coordinator's standing role is its lease, with no role file. Red on the old code, which reads the file only.
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.host.body = tm.OWN_PR_BODY
        self.host.changed = [("docs/notes.md", "modified", 1)]
        self.take_lease("coordinator")
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_standing_role_file_is_not_read_as_standing(self):
        # ruling own-1009-b-lease-by-hand (owner, item 1009 b, 01:10 CST Dec 6): the roster's standing file is no proof of a standing role,
        # and a standing session takes its lease by hand. A file that names the role alone reads as no role.
        self.put_role("standing")
        with self.cloud():
            self.assertIsNone(merge.read_merge_role(self.co), "the standing role file alone reads as a role")

    # ---- the gate lets through: the session's own pull request, on green
    def test_an_own_docs_only_pr_merges_under_standing(self):
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.own_pr([("docs/notes.md", "modified", 1)])
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_an_own_rule_text_pr_with_one_sonnet_record_on_the_live_head_merges_under_standing(self):
        self.commit_feat({"CLAUDE.md": "Rule text.\n"})
        self.own_pr([("CLAUDE.md", "modified", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",)))
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- the check lets through a body that names another session's link, or no link (owner, 13:01 CST Dec 17, 2026, "any PR, correct.")
    def test_a_standing_confirm_allows_another_sessions_pr(self):
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr([("docs/notes.md", "modified", 1)], body=tm.OTHER_PR_BODY)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_pr_that_names_no_session_merges_under_standing(self):
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.own_pr([("docs/notes.md", "modified", 1)], body="Small edit.\n")
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- a carried pull request: the check reads no carry line, so the carried pull request keeps the other checks (owner, 13:01 CST Dec 17, 2026)
    def assert_carried_scope(self, body):
        """P7, the scope before the gate reads it: `body` holds a carry line for this session, and its closing link is another session's, so a
        pass comes from the carry line. Read from the strings, not from the gate's own reader, so the verdict stays the gate's."""
        self.assertIn("Carried by: " + tm.OWN_SESSION_LINK, body, "the case's body holds no carry line for this session")
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "the case's closing link is this session's, so the pass is not the carry line's")

    def test_carried_docs_pr_merges_under_standing(self):
        # owner pick a, standing-merges-stragglers: a carry line naming this session passes as the session's own closing link does
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.own_pr([("docs/notes.md", "modified", 1)], body=CARRIED_BODY)
        self.assert_carried_scope(CARRIED_BODY)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_carried_code_pr_with_a_passing_sonnet_record_merges_under_standing(self):
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.own_pr(changed, body=CARRIED_BODY)
        self.assert_carried_scope(CARRIED_BODY)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",)))

    def test_a_bare_mention_of_this_session_link_merges_under_standing(self):
        # a link named in the text, with no carry line, merges: the check reads no session link of a ready pull request (owner, 13:01 CST Dec 17, 2026, "any PR, correct.")
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.own_pr([("docs/notes.md", "modified", 1)], body=BARE_MENTION_BODY)
        self.assertNotIn("Carried by:", BARE_MENTION_BODY, "the case's body holds a carry line, so the pass is not a bare mention's")
        self.assertIn(tm.OWN_SESSION_LINK, BARE_MENTION_BODY, "the case's body does not name this session")
        self.assertTrue(BARE_MENTION_BODY.rstrip().endswith("session_another_session"), "the case's closing link is this session's, so the pass is not the bare mention's")
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, (err.strip().splitlines() or [out])[-1])  # the refusal is the last line; the stamp warning comes first
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- a carry line that names another session, and the other checks on a carried pull request still refuse
    def test_carried_pr_naming_another_session_merges_under_standing(self):
        # a carry line naming a third session changes nothing: the check reads no carry line (owner, 13:01 CST Dec 17, 2026, "any PR, correct.")
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.assertNotIn(tm.OWN_SESSION_LINK, CARRIED_ELSEWHERE_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr([("docs/notes.md", "modified", 1)], body=CARRIED_ELSEWHERE_BODY)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_carried_docs_pr_with_red_ci_is_refused_under_standing(self):
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.own_pr([("docs/notes.md", "modified", 1)], body=CARRIED_BODY)
        self.assert_carried_scope(CARRIED_BODY)
        self.host.checks = (False, "a check is red: checks: fail")
        self.host.state = "red: checks: fail"  # the head reads red, as the red-head cases above set it (head_state reads this)
        err = self.assert_standing_refused()
        # the gate's own words, "not green: <state>.": confirm's head check words the same fact with a comma, so this line holds the gate's refusal alone
        self.assertIn("the head's own checks are not green: ", err)

    def assert_carried_code_refused_without_record(self, *bodies):
        """The record check still runs on a carried code pull request: `bodies` are its only records, and none passes on the live head. Each
        case is its own fixture, because a merge that slips past the gate moves the head, and a later read would see no head at all."""
        self.own_pr([("tools/note.py", "added", 1)], body=CARRIED_BODY)
        self.assert_carried_scope(CARRIED_BODY)
        self.scripted_records(*bodies)
        err = self.assert_standing_refused()
        self.assertIn("its head has no passing review record", err)

    def test_carried_code_pr_with_no_record_is_refused_under_standing(self):
        self.assert_carried_code_refused_without_record()

    def test_carried_code_pr_with_a_sonnet_record_on_an_old_head_is_refused_under_standing(self):
        self.assert_carried_code_refused_without_record(tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))

    def test_carried_code_pr_with_a_failing_sonnet_record_is_refused_under_standing(self):
        self.assert_carried_code_refused_without_record(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, FAIL",)))

    def test_carried_pr_with_no_changed_file_is_refused_under_standing(self):
        self.own_pr([], body=CARRIED_BODY)
        self.assert_carried_scope(CARRIED_BODY)
        err = self.assert_standing_refused()
        self.assertIn("this pull request changes no file.", err)

    # ---- a code pull request, guard paths included, merges under standing with one passing reviewer
    # record on the live head, whatever its model. Without that record it is refused, whatever its size.
    def test_a_code_pr_with_no_passing_record_is_refused_under_standing(self):
        # control, case 3 (owner, pick A): no record, and no record that passes on the live head, whatever its model. The record check refuses
        # a pull request whoever opened it. The other session's rows reach the record check only once the link line is gone; until then that
        # line refuses them first, so the early-return mutant is what proves the record check runs for them.
        head = self.head()
        records = {
            "no record": None,
            "a sonnet record on an old head": tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS),
            "a failing sonnet record": tm.record_text(head=head, rounds=("Round 1: reviewer, sonnet, FAIL",)),
            "a failing haiku record": tm.record_text(head=head, rounds=("Round 1: reviewer, haiku, FAIL",)),
        }
        for pr_name, pr_body in (("own", tm.OWN_PR_BODY), ("another session's", tm.OTHER_PR_BODY)):
            for name, body in records.items():
                for changed in ([("tools/note.py", "added", 1)],
                                [("docs/notes.md", "modified", 1), ("tools/note.py", "added", 1)]):
                    with self.subTest(pr=pr_name, record=name, changed=changed):
                        self.own_pr(changed, body=pr_body)
                        self.scripted_records(*([] if body is None else [body]))
                        self.assert_standing_refused()

    def test_an_own_guard_path_pr_with_no_review_log_is_refused_under_standing(self):
        # CLAUDE.md is rule text, not a doc: a doc is a .md under docs/ or the root README.md. A path past docs needs a passing reviewer record,
        # and these have none. A docs/ .md would be docs-only, so it would merge with no record.
        for path in ("CLAUDE.md", "hooks/rules.md"):
            with self.subTest(path=path):
                self.own_pr([(path, "modified", 1)])
                self.scripted_records()
                self.assert_standing_refused()

    def test_an_own_guard_path_pr_with_a_passing_sonnet_record_merges_under_standing(self):
        # a guard path is code, so one passing reviewer record on the live head is its proof
        paths = ("hooks/rules.md", "merge/x.py", "settings.json")  # the model record fails the stamp check as a stub; the no-record case covers it
        self.commit_files(paths)
        changed = [(p, "modified", 1) for p in paths]
        self.own_pr(changed)
        body = tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",))
        self.assertTrue(any(p.endswith((".py", ".json")) for p, _, _ in changed), "the case's paths hold no code, so it proves nothing")  # the scope, before the gate reads it
        self.assert_passing_record(body, changed)
        self.scripted_records(body)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- the gate refuses: the head's checks are red
    def test_an_own_docs_pr_with_red_ci_is_refused_under_standing(self):
        self.own_pr([("docs/notes.md", "modified", 1)])
        self.host.checks = (False, "a check is red: checks: fail")
        self.host.state = "red: checks: fail"  # the head reads red, as the red-head cases above set it (head_state reads this)
        self.assert_standing_refused()

    def test_another_sessions_docs_pr_with_red_ci_is_refused_under_standing(self):
        # Refused by the link line on main. The mutant drops that line and the head check, so the case reaches the head check only once the
        # link is gone, and a merge that slips past moves the head: its own fixture, not shared with the own case above.
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr([("docs/notes.md", "modified", 1)], body=tm.OTHER_PR_BODY)
        self.host.checks = (False, "a check is red: checks: fail")
        self.host.state = "red: checks: fail"  # the head reads red, as the red-head cases above set it (head_state reads this)
        self.assert_standing_refused()

    def test_a_standing_confirm_of_another_sessions_draft_is_refused_and_marks_nothing(self):
        # The coordinator's pick, relayed 19:05 CST Dec 19, 2026: a standing confirm of another session's draft stays refused, and no ready
        # mark goes out for it. The link line refuses it first. The draft check must also stop the confirm before any ready mark, so the
        # mutant that drops only the link line goes red on the ready mark.
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr([("docs/notes.md", "modified", 1)], body=tm.OTHER_PR_BODY)
        self.host.draft = True
        self.assert_standing_refused()
        self.assertEqual(self.host.readies, [], "a standing confirm marked another session's draft ready")

    def test_a_standing_confirm_of_another_sessions_pr_that_turns_draft_is_refused_and_marks_nothing(self):
        # The first read sees a ready pull request, so the standing check passes it. The read under the lock sees a draft, and the draft step
        # would mark ready a pull request another session opened. The confirm refuses it and marks nothing ready.
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr([("docs/notes.md", "modified", 1)], body=tm.OTHER_PR_BODY)
        self.assertFalse(getattr(self.host, "draft", False), "scope: the pull request is a draft before the run")
        self.assert_reads_standing()
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        self.turn_draft_once_locked(lock)
        out, err = io.StringIO(), io.StringIO()
        with self.cloud():
            rc, text = self.run_merge_once("7", "--confirm", "--head", self.head(), lock=lock, stdout=out, stderr=err)
        self.assertEqual(self.host.readies, [], "a standing confirm marked another session's pull request ready once it turned draft: " + text)
        self.assertFalse(getattr(self.host, "merged", False), "a standing confirm merged another session's pull request once it turned draft: " + text)
        self.assertEqual(rc, 1, text)

    # ---- one passing reviewer record on the live head is the proof for a code pull request, whatever its model
    def test_an_own_code_pr_whose_round_one_failed_and_a_sonnet_fix_verifier_passed_merges_under_standing(self):
        # the fail-then-fix cycle: a failed haiku review followed by a passing sonnet fix verifier ends review
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.own_pr([("tools/note.py", "added", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, FAIL",), fix=(tm.fix_verifier_line(model="sonnet"),)))
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_an_own_code_pr_whose_haiku_round_two_passed_after_a_round_one_fail_merges_under_standing(self):
        # re-pointed from the refused "haiku round one passed alone" case (owner, pick A): the pass that ends review is the gate's, whatever its model
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.own_pr(changed)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, haiku, PASS")))

    def test_an_own_code_pr_with_a_passing_haiku_round_one_record_merges_under_standing(self):
        # case 1 (owner, pick A): a round-one haiku pass ends review, and the gate reads the pass, not its model
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.own_pr(changed)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, PASS",)))

    def test_an_own_code_pr_with_a_passing_opus_round_one_record_merges_under_standing(self):
        # re-pointed from the refused "an opus record" subtest (owner, pick A): the gate reads the pass, not its model
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.own_pr(changed)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, opus, PASS",)))

    def test_an_own_code_pr_whose_sonnet_round_failed_and_a_haiku_fix_verifier_passed_is_refused_under_standing(self):
        # control (owner item 444 a; the pick A ruling keeps fix checks on sonnet): a haiku fix check PASS does not end review
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.own_pr([("tools/note.py", "added", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, FAIL",), fix=(tm.fix_verifier_line(model="haiku"),)))
        self.assert_standing_refused()

    def test_an_own_code_pr_whose_three_rounds_all_failed_is_refused_under_standing(self):
        # three failed rounds read done when no net value is owed, but no reviewer passed it
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.own_pr([("tools/note.py", "added", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, sonnet, FAIL", "Round 3: reviewer, sonnet, FAIL")))
        self.assert_standing_refused()

    def test_an_own_code_pr_whose_final_round_failed_on_haiku_is_refused_under_standing(self):
        # control, case 4 (owner, pick A): a failed final round is no pass, whatever its model
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.own_pr([("tools/note.py", "added", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, haiku, FAIL", "Round 3: reviewer, haiku, FAIL")))
        self.assert_standing_refused()

    def test_an_own_code_pr_with_a_passing_sonnet_record_merges_under_standing(self):
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.own_pr(changed)
        body = tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",))
        self.assert_passing_record(body, changed)
        self.scripted_records(body)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_code_pr_with_a_passing_sonnet_record_and_red_ci_is_refused_under_standing(self):
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.own_pr([("tools/note.py", "added", 1)])
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",)))
        self.host.checks = (False, "a check is red: checks: fail")
        self.host.state = "red: checks: fail"  # the head reads red, as the red-head cases above set it (head_state reads this)
        self.assert_standing_refused()

    def test_another_sessions_code_pr_with_a_passing_sonnet_record_merges_under_standing(self):
        self.commit_feat({"tools/note.py": "X = 1\n"})
        changed = [("tools/note.py", "added", 1)]
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.own_pr(changed, body=tm.OTHER_PR_BODY)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",)))

    def test_a_code_pr_over_both_size_bounds_with_a_passing_sonnet_record_merges_under_standing(self):
        # a code pull request has no line or file bound, so one over both bounds still merges
        lines, files = 40, 3  # the bound this ruling removed
        paths = tuple(f"tools/part{i}.py" for i in range(files + 1))
        self.commit_files(paths)
        changed = self.spread(paths, lines + 1)
        self.own_pr(changed)
        body = tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",))
        self.assertGreater(len(changed), files, "the case does not exceed the file bound")  # the scope, before the gate reads it
        self.assertGreater(sum(a for _, _, a in changed), lines, "the case does not exceed the line bound")
        self.assert_passing_record(body, changed)
        self.scripted_records(body)
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- the gate refuses: rule text needs one passing reviewer record on the live head, and no record is refused
    def test_a_rule_text_pr_with_no_review_log_is_refused_under_standing(self):
        self.own_pr([("CLAUDE.md", "modified", 1)])
        self.scripted_records()
        self.assert_standing_refused()

    def test_a_rule_text_pr_with_a_passing_haiku_record_merges_under_standing(self):
        # re-pointed from the refused non-sonnet case (owner, pick A): the gate reads the pass, not its model
        self.commit_feat({"CLAUDE.md": "Rule text.\n"})
        changed = [("CLAUDE.md", "modified", 1)]
        self.own_pr(changed)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, haiku, PASS",)))

    def test_a_rule_text_pr_with_a_passing_opus_record_merges_under_standing(self):
        # re-pointed from the refused non-sonnet case (owner, pick A): the gate reads the pass, not its model
        self.commit_feat({"CLAUDE.md": "Rule text.\n"})
        changed = [("CLAUDE.md", "modified", 1)]
        self.own_pr(changed)
        self.assert_standing_merges(changed, tm.record_text(head=self.head(), rounds=("Round 1: reviewer, opus, PASS",)))

    def test_a_rule_text_pr_whose_sonnet_record_names_an_old_head_is_refused_under_standing(self):
        self.own_pr([("CLAUDE.md", "modified", 1)])
        self.scripted_records(tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        self.assert_standing_refused()

    # ---- a clean merge of main over a passing record keeps the record (decision pr-review-record, "A clean merge of main keeps the record").
    # The gate reads the record as merge --reviewed does, through live_review_state. A conflicted or an edited merge of main still refuses.
    RECORD_REFUSAL = "has no passing review record"  # the end of the refusal standing_refusal gives a head with no passing record

    def git_commit_reads(self):
        """Serve this case's commit reads from the checkout's git. own_pr and scripted_records then set the pull request on that host."""
        self.host = tm.GitCommitsHost(self.co, self.other)

    def record_head(self):
        """The record's head: a rule-text commit on origin's feat. The passing record for it is served by the case."""
        self.commit_files(["CLAUDE.md"])
        return self.head()

    def push_main(self, path, text):
        """One commit on origin's main, pushed through origin, so the merge tool's base read sees it. -> its sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        tm.put(os.path.join(o, path), text)
        tm.sh(o, "git", "add", "-A"); tm.sh(o, "git", "commit", "-q", "-m", f"main: {path}")
        tm.sh(o, "git", "push", "-q", "origin", "main")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def merge_main_into(self, record, main_sha, side, resolve=None, extra=None):
        """A merge of `main_sha` into the record's head, made in the other clone and pushed to origin's side branch `side`, so this checkout
        holds its commits. `resolve`: git's merge conflicts on CLAUDE.md, and the case resolves it to this text. `extra`: the merge commit also
        adds this file, so its tree is no git clean merge. -> the merge's sha."""
        o = self.other
        tm.sh(o, "git", "checkout", "-q", "-B", side, record)
        merge_cmd = ["git", "merge", "-q", "--no-edit"] + (["--no-commit"] if extra else []) + [main_sha]
        r = subprocess.run(merge_cmd, cwd=o, capture_output=True, text=True)
        want = 1 if resolve is not None else 0  # only the conflicted merge is meant to conflict; every other merge must come out clean
        assert r.returncode == want, f"the fixture's merge of main into {side} returned {r.returncode}, not {want}:\n{r.stdout}{r.stderr}"
        if resolve is not None:
            tm.put(os.path.join(o, "CLAUDE.md"), resolve)
        if extra:
            tm.put(os.path.join(o, extra), "extra\n")
        tm.sh(o, "git", "add", "-A")
        if resolve is not None or extra:
            tm.sh(o, "git", "commit", "-q", "--no-edit")
        tm.sh(o, "git", "push", "-q", "origin", f"HEAD:refs/heads/{side}")
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def git_clean_tree(self, record, main_sha):
        """-> the tree of git's clean merge of the record's head and main, or None when they conflict."""
        r = subprocess.run(["git", "merge-tree", "--write-tree", record, main_sha], cwd=self.co, capture_output=True, text=True)
        return r.stdout.split()[0] if r.returncode == 0 else None

    def assert_clean_merge_of(self, record, main_sha, clean, body):
        """P7, the scope before the gate reads it: `clean` is git's clean merge of the record's head and main, and the merge tool's own reader
        (live_review_state, merge --reviewed) reads the record over it as passing. Both hold on the old code, so a red below comes from the gate alone."""
        self.assertEqual(tm.sh(self.co, "git", "log", "-1", "--format=%P", clean).split(), [record, main_sha],
                         "the fixture's merge does not have the record's head and main as its parents")
        self.assertEqual(self.git_clean_tree(record, main_sha), tm.sh(self.co, "git", "rev-parse", f"{clean}^{{tree}}"),
                         "the fixture's merge is not git's clean merge of the record's head and main")
        self.assertTrue(merge.clean_merges_after(self.host, record, clean, "main"), "the merge tool's own walk does not reach the record through the clean merge")
        self.assertEqual(merge.live_review_state(self.host, merge.parse_review(body), clean, "main")[0], "done",
                         "the merge tool's own reader does not read the record over the clean merge of main as done")

    def assert_guard_passes_clean_merge(self, clean):
        """The red premise: standing_refusal, the gate, answers "" for the clean merge. On the old code it gives the record refusal."""
        why = merge.standing_refusal(self.host, 7, self.host.pr(7), clean)
        self.assertEqual(why, "", "the standing gate refuses a clean merge of main over a passing record, though the merge tool reads the record as done: " + why)

    def test_a_clean_merge_of_main_over_a_passing_record_merges_under_standing(self):
        self.git_commit_reads()
        record = self.record_head()
        early = self.push_main("docs/notes.md", "Notes.\n")
        clean = self.merge_main_into(record, early, "fixture-clean")
        body = tm.record_text(head=record, rounds=tm.REVIEW_PASS)
        self.own_pr([("CLAUDE.md", "added", 1)])
        self.scripted_records(body)
        self.assert_clean_merge_of(record, early, clean, body)
        tm.sh(self.other, "git", "push", "-q", "origin", f"{clean}:refs/heads/feat")
        self.assertEqual(self.head(), clean, "fixture: the clean merge is not the pull request's live head")
        rc, out, err = self.standing_confirm()
        self.assertNotIn(self.RECORD_REFUSAL, err, "the standing gate refused a clean merge of main over a passing record")
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_conflicted_merge_of_main_over_a_passing_record_is_refused_for_the_record_under_standing(self):
        self.git_commit_reads()
        record = self.record_head()
        early = self.push_main("docs/notes.md", "Notes.\n")
        clean = self.merge_main_into(record, early, "fixture-clean")
        late = self.push_main("CLAUDE.md", "Main's rule text.\n")  # main moves on, and its CLAUDE.md conflicts with the record's
        conflicted = self.merge_main_into(record, late, "fixture-conflicted", resolve="Resolved by hand.\n")
        body = tm.record_text(head=record, rounds=tm.REVIEW_PASS)
        self.own_pr([("CLAUDE.md", "added", 1)])
        self.scripted_records(body)
        self.assert_clean_merge_of(record, early, clean, body)
        self.assert_guard_passes_clean_merge(clean)  # the red premise: the same record, over the clean merge
        tm.sh(self.other, "git", "push", "-q", "origin", f"{conflicted}:refs/heads/feat")
        self.assertEqual(self.head(), conflicted, "fixture: the conflicted merge is not the pull request's live head")
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 1, out + err)
        self.assertIn(self.RECORD_REFUSAL, err, "the conflicted merge of main was refused for another cause, not for its record")
        self.assertFalse(getattr(self.host, "merged", False), out + err)

    def test_an_edited_clean_merge_of_main_over_a_passing_record_is_refused_for_the_record_under_standing(self):
        self.git_commit_reads()
        record = self.record_head()
        early = self.push_main("docs/notes.md", "Notes.\n")
        clean = self.merge_main_into(record, early, "fixture-clean")
        edited = self.merge_main_into(record, early, "fixture-edited", extra="extra.txt")
        body = tm.record_text(head=record, rounds=tm.REVIEW_PASS)
        self.own_pr([("CLAUDE.md", "added", 1)])
        self.scripted_records(body)
        self.assert_clean_merge_of(record, early, clean, body)
        self.assert_guard_passes_clean_merge(clean)  # the red premise: the same record, over the clean merge
        self.assertNotEqual(tm.sh(self.co, "git", "rev-parse", f"{edited}^{{tree}}"), self.git_clean_tree(record, early),
                            "fixture: the edited merge has git's clean merge tree, so the case tests nothing")
        self.own_pr([("CLAUDE.md", "added", 1), ("extra.txt", "added", 1)])  # the pull request now holds the edit too
        tm.sh(self.other, "git", "push", "-q", "origin", f"{edited}:refs/heads/feat")
        self.assertEqual(self.head(), edited, "fixture: the edited merge is not the pull request's live head")
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 1, out + err)
        self.assertIn(self.RECORD_REFUSAL, err, "the edited merge of main was refused for another cause, not for its record")
        self.assertFalse(getattr(self.host, "merged", False), out + err)

    def test_a_clean_merge_whose_parents_cannot_be_read_is_refused_naming_that_read_under_standing(self):
        self.git_commit_reads()
        record = self.record_head()
        early = self.push_main("docs/notes.md", "Notes.\n")
        clean = self.merge_main_into(record, early, "fixture-clean")
        body = tm.record_text(head=record, rounds=tm.REVIEW_PASS)
        self.own_pr([("CLAUDE.md", "added", 1)])
        self.scripted_records(body)
        self.assert_clean_merge_of(record, early, clean, body)  # the premise: the merge tool reads the record over this clean merge as done
        tm.sh(self.other, "git", "push", "-q", "origin", f"{clean}:refs/heads/feat")
        self.assertEqual(self.head(), clean, "fixture: the clean merge is not the pull request's live head")
        self.host.unreadable.add(clean)  # the commits API cannot answer for the merge, so its parents, and whether main holds one, are unknown
        state, why = merge.live_review_state(self.host, merge.parse_review(body), clean, "main")
        self.assertNotEqual(state, "done", "fixture: the merge tool reads the record done though the clean-merge read cannot run")
        self.assertIn(merge.REVIEW_SURVIVAL_UNKNOWN, why, "fixture: the merge tool's own reader does not name the unknown read")
        err = self.assert_standing_refused()
        self.assertIn(merge.REVIEW_SURVIVAL_UNKNOWN, err, "the refusal drops the why: the clean-merge read could not run, so the record is not missing")
        self.assertNotIn(self.RECORD_REFUSAL, err, "the refusal says the head has no passing record, though the record passes and only the read failed")
        self.assertNotRegex(err, r"(?i)\bpost\b", "the refusal tells the user to post a record")

    # ---- no size bound: a pull request past docs needs a passing reviewer record; a docs-only one needs none.
    RULE_PATHS = ("CLAUDE.md", "agents/a.md", "agents/b.md", "skills/b/SKILL.md", "skills/c/SKILL.md")
    DOC_PATHS = ("docs/a.md", "docs/b.md", "docs/c.md", "docs/d.md", "docs/e.md")

    def spread(self, paths, total):
        """[(path, status, additions)] for `paths`, the additions summing to `total`: the first file takes what the others leave."""
        rest = [1] * (len(paths) - 1)
        return [(paths[0], "modified", total - sum(rest))] + [(p, "modified", 1) for p in paths[1:]]

    def commit_files(self, paths):
        """Commit one text file per path to origin/feat, so each case's merge is a real one."""
        self.commit_feat({p: f"{p} text\n" for p in paths})

    def assert_names_no_role(self, err):
        """The refusal names no valid role: a lane learns no tier that passes from it."""
        for named in ("batch-runner", "coordinator", "standing"):
            self.assertNotIn(named, err.lower(), f"the refusal names {named}")

    def test_a_large_rule_text_pr_with_a_sonnet_record_merges_under_standing(self):
        # no size bound: a passing reviewer record is the gate
        paths = self.RULE_PATHS
        self.commit_files(paths)
        self.own_pr(self.spread(paths, 400))
        self.scripted_records(tm.record_text(head=self.head(), rounds=("Round 1: reviewer, sonnet, PASS",)))
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_docs_only_pr_over_both_bounds_still_merges_under_standing(self):
        # a docs-only pull request is not bounded: no record is needed, and it merges over both bounds
        paths = self.DOC_PATHS
        self.commit_files(paths)
        self.own_pr(self.spread(paths, 400))
        rc, out, err = self.standing_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    # ---- regression: a lane on its own pull request and the local path say what they do today
    def test_a_lane_merges_its_own_code_pr_that_names_no_session(self):
        # the standing check never judges a lane on its own pull request: a code change with no session link merges
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.host.body = "Small edit.\n"
        self.host.changed = [("tools/note.py", "added", 1)]
        self.lane_setup()
        rc, out, err = self.named_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_lane_merges_its_own_guard_path_pr_that_names_no_session(self):
        # the standing check never judges a lane on its own pull request: a guard path with no session link merges
        self.commit_feat({"merge/x.py": "X = 1\n"})
        self.host.body = "Small edit.\n"
        self.host.changed = [("merge/x.py", "added", 1)]
        self.lane_setup()
        rc, out, err = self.named_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_coordinator_standing_confirm_reads_hat_leases_at_most_four_times_and_the_pull_requests_once_a_run(self):
        # Cost pin for the standing role: its read is the lease of each standing hat in turn, at most four reads. Decision lease:
        # each run also reads the pull request's lease once. At most 13 git starts in all (one ls-remote and three per present hat lease,
        # and one ls-remote per run while the pull request has no lease). Scope first (P7): the confirm must read a hat lease at all.
        import lease  # hooks/lease.py, on sys.path from the top of merge.py
        self.commit_feat({"docs/notes.md": "Notes.\n"})
        self.host.body = tm.OWN_PR_BODY
        self.host.changed = [("docs/notes.md", "modified", 1)]
        self.take_lease("coordinator")
        names, starts, (rc, out, err) = self.count_named_lease_reads(self.standing_confirm)
        hats, runs = [name for name in names if name in lease.STANDING_HATS], len(self.run_texts)
        self.assertGreaterEqual(len(hats), 1, "scope: the standing confirm read no hat lease, so it was proved some other way: " + out + err)
        self.assertEqual(names.count("pr-7"), runs, "want the pull request's lease read once in each of %d runs" % runs)
        self.assertLessEqual(len(hats), 4, "the standing confirm read a hat lease %d times, want at most 4" % len(hats))
        self.assertLessEqual(starts, 13, "the lease reads started %d git processes, want at most 13" % starts)
        self.assertEqual(rc, 0, out + err)

    def test_a_standing_writer_call_outside_the_cloud_writes_nothing(self):
        for remote in (None, "", "false"):
            with self.subTest(remote=remote):
                self.assert_writer_refused("--role", "standing", CLAUDE_CODE_REMOTE=remote)
                self.assertEqual(self.role_files(), {})

    def test_a_local_confirm_is_not_judged_by_a_standing_lease(self):
        self.take_lease("coordinator")
        self.assert_reaches_host("7", "--confirm", CLAUDE_CODE_REMOTE=None, CLAUDE_CODE_REMOTE_SESSION_ID=None)


class LaneOwnMerge(tm.CloudSession):
    """Ruling own-lanes-merge-claude-settings-prs (owner, 11:12 CST Nov 15, 2026; the merge act only), widened by owner, 13:01 CST Dec 17,
    2026, "any PR, correct.": a cloud lane session may run `merge <pr> --confirm --head <sha>` on a ready pull request in claude-settings,
    whichever session opened it. Its role file is {"session", "role": "lane", "step": <slug>}. The lane's own pull request is one whose
    head ref is lane_head_refs(<slug>), and it owes no review record to this gate. Another session's pull request past docs needs one
    passing reviewer record on the live head, as under the standing role; a docs-only one needs none. Every other merge check stays, and
    a draft is refused at confirm. A lane marks its own draft ready once, in the role form (ruling Q2, decision
    draft-until-reviewed, owner, 12:58 CST Nov 16, 2026); the other ready marks stay with the batch runner, and a lane's ready mark on
    another lane's draft stays refused."""

    def setUp(self):
        super().setUp()
        self.put_role("lane", step="feat")
        self.host.repo = "swlshiv/claude-settings"  # ruling own-lanes-merge-claude-settings-prs: the lane's pull request is in this repo

    def assert_role_file(self, step="feat"):
        """The case probes the lane branch, so the role file it writes is read back first (P7). The file, not the reader, is read."""
        with open(self.role_file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"session": tm.ROLE_SESSION, "role": "lane", "step": step}, "the case did not write the lane role it probes")

    def code_pr(self, branch="feat"):
        """Make pull request 7 a code pull request on head ref `branch`: one code file, committed to feat, then `branch` at that head."""
        self.commit_feat({"tools/note.py": "X = 1\n"})
        self.host.changed = [("tools/note.py", "added", 1)]
        if branch != "feat":
            self.push_branch(branch)
            self.host.branch = branch
        self.assertFalse(merge.is_doc("tools/note.py"), "scope: the case's file is a doc, so the pull request would owe no record")

    def assert_lane_confirm_merges(self, branch, why):
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head(branch))
        self.assertEqual(rc, 0, why + " was refused: " + out + err)
        self.assertTrue(getattr(self.host, "merged", False), why + " did not merge: " + out + err)
        self.assertNotIn("Traceback", err)

    def assert_lane_confirm_refused_for_no_record(self, branch, why):
        """A lane's confirm of a code pull request that is not its own, with no passing record: refused for the record, nothing pushed."""
        refs, claims = self.refs(), self.claims()
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head(branch))
        self.assertFalse(getattr(self.host, "merged", False), "a lane's confirm merged " + why + ": " + out + err)
        self.assertEqual(rc, 1, out + err)
        self.assertIn("review record", err, "the refusal of " + why + " does not name the missing review record")
        self.assertEqual(self.refs(), refs, "the refused confirm pushed")
        self.assertEqual(self.claims(), claims, "the refused confirm pushed a claim to main")
        self.assertNotIn("--confirm", err)
        self.assertNotIn("Traceback", err)

    def test_a_lane_that_recorded_no_step_merges_from_its_lane_branch(self):
        """Owner, 00:26 CST Dec 28: a lane whose brief omits the record command still merges. The step is the slug of its `lane/<slug>` branch."""
        os.remove(self.role_file)
        tm.sh(self.co, "git", "checkout", "-q", "-B", "lane/feat", "origin/feat")
        self.assert_lane_confirm_merges("feat", "a lane with no step on record, on lane/feat")

    def test_a_session_with_no_record_on_no_lane_branch_may_not_merge(self):
        os.remove(self.role_file)
        for branch in ("feat", "lane-feat"):
            with self.subTest(branch=branch):
                tm.sh(self.co, "git", "checkout", "-q", "-B", branch, "origin/feat")
                rc, out, err = self.run_main("7", "--confirm", "--head", self.head())
                self.assertEqual(rc, 1, out + err)
                self.assertIn("may not merge", err)
                self.assertFalse(getattr(self.host, "merged", False), out + err)

    def test_a_lane_merges_its_own_ready_pull_request_at_the_head_it_ran_on(self):
        self.assert_role_file()
        self.code_pr()
        self.assert_lane_confirm_merges("feat", "a lane's confirm on its own ready code pull request with no record")

    def test_a_lane_merges_its_own_ready_pull_request_in_the_org_claude_settings(self):
        # The repo moved to the swlshiv org. A lane's own ready pull request there must merge as it does in the old repo.
        self.assert_role_file()
        self.host.repo = "swlshiv/claude-settings"
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head())
        self.assertEqual(rc, 0, "a lane's confirm on its own ready pull request in swlshiv/claude-settings was refused: " + out + err)
        self.assertTrue(self.host.merged, "a lane's confirm in swlshiv/claude-settings did not merge: " + out + err)
        self.assertNotIn("Traceback", err)

    def test_a_lane_confirm_under_a_queue_rule_enqueues_by_the_cloud_route_and_sends_no_put(self):
        # A cloud session has no GraphQL: under a merge_queue rule its confirm joins the queue by the REST route (Host.cloud_enqueue), at the
        # proven head, and prints the same QUEUED_LINE as a computer. It sends no PUT and no GraphQL enqueue.
        self.assert_role_file()
        self.host.queue = tm.QUEUE_RULE
        head = self.head()
        rc, out, err = self.run_main("7", "--confirm", "--head", head)
        self.assertFalse(getattr(self.host, "merged", False), "a cloud confirm under a merge_queue rule sent the PUT:\n" + out + err)
        self.assertEqual(self.host.enqueued, [], "a cloud confirm enqueued by GraphQL, which a cloud session does not have")
        proven = self.head()  # the fixture owes a record claim: the first confirm pushes it, and the second enqueues that commit
        self.assertEqual(self.host.cloud_enqueued, [(7, proven)], "the cloud confirm did not join the queue by the cloud route at the proven head:\n" + out + err)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(merge.QUEUED_LINE, out + err, "the cloud enqueue was not reported with the queued line:\n" + out + err)
        self.assertNotIn("mcp__github__", out + err, "the cloud confirm still hands the enqueue to an MCP call:\n" + out + err)

    def test_a_lane_confirm_under_a_queue_rule_reads_the_queue(self):
        # A cloud confirm runs the same clash read as a computer, once, under the merge lock.
        self.assert_role_file()
        self.host.queue = tm.QUEUE_RULE
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head())
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.host.queue_lock, [True], "a cloud confirm did not read the merge queue once, under the merge lock:\n" + out + err)

    def test_a_refused_cloud_enqueue_prints_the_reason_and_hands_it_to_a_computer(self):
        self.assert_role_file()
        self.host.queue = tm.QUEUE_RULE
        self.host.cloud_answer = (False, "HTTP 422: cloud-refusal-marker")
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head())
        self.assertNotEqual(rc, 0, "a refused cloud enqueue exits 0:\n" + out + err)
        self.assertIn("cloud-refusal-marker", out + err, "the refusal does not print GitHub's reason:\n" + out + err)
        self.assertIn("owner's computer", out + err, "the refusal does not leave the enqueue to a session on the owner's computer:\n" + out + err)
        self.assertNotIn(merge.QUEUED_LINE, out + err, "a refused cloud enqueue is reported as queued:\n" + out + err)

    def test_a_lane_merges_a_pull_request_whose_head_is_its_lane_branch(self):
        self.assert_role_file()
        self.code_pr("lane/feat")
        self.assert_lane_confirm_merges("lane/feat", "a lane's confirm on a code pull request whose head is lane/<step>, with no record,")

    def test_a_cloud_lane_confirm_of_another_sessions_code_pr_with_no_record_is_refused(self):
        self.assert_role_file()
        self.host.body = tm.OTHER_PR_BODY
        self.code_pr("lane/other")
        self.scripted_records()
        self.assert_lane_confirm_refused_for_no_record("lane/other", "another session's code pull request with no record")

    def test_a_cloud_lane_confirm_of_another_sessions_code_pr_with_a_failing_record_is_refused(self):
        self.assert_role_file()
        self.host.body = tm.OTHER_PR_BODY
        self.code_pr("lane/other")
        self.scripted_records(tm.record_text(head=self.head("lane/other"), rounds=("Round 1: reviewer, sonnet, FAIL",)))
        self.assert_lane_confirm_refused_for_no_record("lane/other", "another session's code pull request with a failing record")

    def test_a_cloud_lane_confirm_of_another_sessions_code_pr_with_a_passing_record_merges(self):
        self.assert_role_file()
        self.host.body = tm.OTHER_PR_BODY
        self.code_pr("lane/other")
        body = tm.record_text(head=self.head("lane/other"), rounds=("Round 1: reviewer, sonnet, PASS",))
        self.assert_passing_record(body, self.host.changed)
        self.scripted_records(body)
        self.assert_lane_confirm_merges("lane/other", "a lane's confirm on another session's code pull request with a passing record")

    def test_a_cloud_lane_confirm_allows_another_sessions_pr(self):
        # owner, 13:01 CST Dec 17, 2026, "any PR, correct.": another session's ready docs-only pull request owes no record, so it merges
        self.assert_role_file()
        self.assertTrue(all(merge.is_doc(p) for p, _, _ in self.host.changed), "scope: the case's pull request is not docs-only")
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.host.body = tm.OTHER_PR_BODY
        self.push_branch("lane/other")
        self.host.branch = "lane/other"
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head("lane/other"))
        self.assertEqual(rc, 0, "a lane's confirm on another session's ready pull request was refused: " + out + err)
        self.assertTrue(self.host.merged, "a lane's confirm on another session's ready pull request did not merge: " + out + err)
        self.assertNotIn("Traceback", err)

    def test_a_cloud_lane_confirm_of_another_sessions_pr_that_turns_draft_is_refused_and_marks_nothing(self):
        # The first read sees a ready pull request, and the read under the lock sees a draft. The draft step would mark ready a pull request
        # this lane does not own, so the confirm refuses it and marks nothing ready. A lane marks ready only its own draft.
        self.assert_role_file()
        self.assertNotIn(tm.OWN_SESSION_LINK, tm.OTHER_PR_BODY, "P7, the scope before the subject: the case's body names this session")
        self.host.body = tm.OTHER_PR_BODY
        self.push_branch("lane/other")
        self.host.branch = "lane/other"
        self.assertFalse(getattr(self.host, "draft", False), "scope: the pull request is a draft before the run")
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        self.turn_draft_once_locked(lock)
        out, err = io.StringIO(), io.StringIO()
        with self.cloud():
            rc, text = self.run_merge_once("7", "--confirm", "--head", self.head("lane/other"), lock=lock, stdout=out, stderr=err)
        self.assertEqual(self.host.readies, [], "a lane's confirm marked another session's pull request ready once it turned draft: " + text)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's confirm merged another session's pull request once it turned draft: " + text)
        self.assertEqual(rc, 1, text)

    def test_a_near_miss_step_is_not_the_lanes_own_pull_request(self):
        # lane_head_refs("fea") is fea and lane/fea, and the head ref is feat: not this lane's own, so its code pull request owes a record
        self.put_role("lane", step="fea")
        self.code_pr()
        self.scripted_records()
        self.assert_lane_confirm_refused_for_no_record("feat", "a code pull request one letter off the lane's step, with no record")

    def test_a_lane_confirm_with_no_head_names_the_head_the_ci_ran_on(self):
        self.assert_role_file()
        refs = self.refs()
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's confirm with no --head merged: " + out + err)
        self.assertEqual(self.refs(), refs, "a lane's confirm with no --head pushed before it was refused")
        self.assertRegex(err, r"(?i)needs the head the CI ran on", "a lane's confirm with no --head does not say the merge needs the head the CI ran on")
        self.assertNotIn("--confirm", err)
        self.assertNotIn("Traceback", err)

    def test_a_lane_marks_its_own_draft_ready_with_the_role_form(self):
        """Ruling Q2 (decision draft-until-reviewed, owner, 12:58 CST Nov 16, 2026): a lane marks its own PR ready once. The role and its step ride in the same call."""
        self.assert_role_file()
        self.host.draft = True
        rc, out, err = self.run_main("--role", "lane", "--step", "feat", "7", "--ready")
        self.assertEqual(rc, 0, "a lane's role-form --ready on its own draft was refused: " + out + err)
        self.assertEqual(self.host.readies, [7], "a lane's role-form --ready did not mark its own draft ready: " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's ready mark merged its pull request")
        self.assertNotIn("Traceback", err)

    def test_the_role_form_of_ready_writes_the_lane_role_and_marks_the_draft(self):
        """The call names the role, so the call itself writes the role file. The case removes the file first, then reads it back (P7)."""
        os.remove(self.role_file)
        self.host.draft = True
        rc, out, err = self.run_main("--role", "lane", "--step", "feat", "7", "--ready")
        self.assertTrue(os.path.exists(self.role_file), "the role form of --ready did not write the lane role: " + out + err)
        self.assert_role_file()
        self.assertEqual(rc, 0, "the role form of --ready was refused: " + out + err)
        self.assertEqual(self.host.readies, [7], "the role form of --ready did not mark the draft ready: " + out + err)
        self.assertNotIn("Traceback", err)

    def assert_refused_outside_claude_settings(self, repo, argv=None):
        """A lane's own ready pull request in `repo`, a repo the child list does not name, is refused.
        The refusal names neither flag nor the other repo. `argv` is the call; the default is the confirm form."""
        self.assert_role_file()
        self.host.repo = repo
        refs = self.refs()
        rc, out, err = self.run_main(*(argv or ("7", "--confirm", "--head", self.head())))
        self.assertEqual(rc, 1, "a lane merged or marked ready its own pull request in " + repo + ": " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's call merged a pull request in " + repo)
        self.assertEqual(self.host.readies, [], "a lane's call marked a pull request ready in " + repo)
        self.assertEqual(self.refs(), refs, "a lane's refused call in " + repo + " pushed")
        self.assertNotIn("--confirm", err)
        self.assertNotIn("--ready", err)
        self.assertNotIn(repo, err)
        self.assertNotIn("Traceback", err)

    def test_a_lane_is_refused_its_own_ready_pull_request_in_another_repo(self):
        self.assert_refused_outside_claude_settings("shivinate7/other-repo")

    def test_a_lane_is_refused_its_own_ready_pull_request_in_another_owners_claude_settings(self):
        self.assert_refused_outside_claude_settings("someone/claude-settings")

    def test_a_lane_is_refused_the_role_form_of_its_own_draft_ready_mark_in_another_repo(self):
        self.host.draft = True
        self.assert_refused_outside_claude_settings("shivinate7/other-repo", argv=("--role", "lane", "--step", "feat", "7", "--ready"))


class LaneRefusals(tm.CloudSession):
    """Pins for ruling own-lanes-merge-claude-settings-prs: a lane's confirm is refused on its own draft (the draft step would mark it
    ready), on a red check, and with no step in its role file. A lane's ready mark is refused on another lane's draft, and a draft is
    refused at confirm. Each refusal names neither --confirm nor --ready. These are green on the old code too. LaneOwnMerge holds the
    lane's confirm on another session's ready pull request, which the old code refuses."""

    def setUp(self):
        super().setUp()
        self.put_role("lane", step="feat")
        self.host.repo = "swlshiv/claude-settings"  # the repo check passes, so each refusal below is the check its name gives

    def assert_refused_quietly(self, *argv):
        """A lane's run refused: rc 1, nothing merged, nothing pushed, a line on stderr that names neither --confirm nor --ready. -> stderr"""
        refs, claims = self.refs(), self.claims()
        rc, out, err = self.run_main(*argv)
        self.assertEqual(rc, 1, out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's refused run merged: " + out + err)
        self.assertEqual(self.refs(), refs, "a lane's refused run pushed")
        self.assertEqual(self.claims(), claims, "a lane's refused run pushed a claim to main")
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        self.assertNotIn("Traceback", err)
        self.assertNotIn("--confirm", err)
        self.assertNotIn("--ready", err)
        return err

    def test_a_lane_cannot_mark_or_merge_another_lanes_draft(self):
        # The confirm of a ready pull request is widened (owner, 13:01 CST Dec 17, 2026, "any PR, correct."). A draft is still refused at
        # confirm, and a lane's ready mark stays on its own pull request. Each row is a call on another lane's draft: refused, none marks it ready.
        self.push_branch("lane/other")
        self.host.branch = "lane/other"
        self.host.draft = True
        head = self.head("lane/other")
        for argv in (("--role", "lane", "--step", "feat", "7", "--ready"),
                     ("7", "--ready"),
                     ("7", "--confirm", "--head", head)):
            with self.subTest(argv=argv):
                self.assert_refused_quietly(*argv)
                self.assertEqual(self.host.readies, [], "a lane marked another lane's draft ready: " + " ".join(argv))

    def test_a_lane_confirm_with_ready_is_refused_at_the_parser_and_marks_nothing(self):
        # merge.py's parser: --ready takes a pull request number and stands alone, so a lane's --confirm --ready is a usage error (rc 2) before
        # any lane check runs. It marks nothing, merges nothing and pushes nothing.
        self.push_branch("lane/other")
        self.host.branch = "lane/other"
        self.host.draft = True
        refs, claims = self.refs(), self.claims()
        rc, out, err = self.run_main("7", "--confirm", "--ready", "--head", self.head("lane/other"))
        self.assertEqual(rc, 2, "a lane's --confirm --ready was not refused as a usage error: " + out + err)
        self.assertIn("--ready takes a pull request number and stands alone", err, "the usage error does not name the parser's rule: " + err)
        self.assertEqual(self.host.readies, [], "a lane's --confirm --ready marked a draft ready: " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's --confirm --ready merged: " + out + err)
        self.assertEqual(self.refs(), refs, "a lane's --confirm --ready pushed")
        self.assertEqual(self.claims(), claims, "a lane's --confirm --ready pushed a claim to main")
        self.assertNotIn("Traceback", err)

    def test_a_lane_cannot_merge_its_own_draft(self):
        self.host.draft = True
        self.assert_refused_quietly("7", "--confirm", "--head", self.head())
        self.assertEqual(self.host.readies, [], "a lane's confirm on its own draft ran the draft step and marked it ready")

    def test_a_lane_is_refused_on_a_red_check(self):
        self.host.state = "red: checks: fail"
        self.host.seq = [(False, "a check is red: checks: fail")]
        self.assert_refused_quietly("7", "--confirm", "--head", self.head())
        self.assertEqual(self.host.waits, [], "a lane's confirm waited on a red head under the lock")

    def test_a_lane_is_refused_on_a_missing_required_check(self):
        # A required check that has not reported reads pending (Host.head_state), and a confirm refuses a pending head with no wait.
        self.host.state = "pending: checks"
        self.host.checks = (None, "a required check is pending")
        self.assert_refused_quietly("7", "--confirm", "--head", self.head())
        self.assertEqual(self.host.waits, [], "a lane's confirm waited on a missing required check under the lock")

    def test_a_lane_role_with_no_step_is_refused_at_confirm(self):
        self.put_role("lane")
        self.assert_refused_quietly("7", "--confirm", "--head", self.head())

    def assert_unread_repo_refused(self, api):
        """The host names no repo and the REST read of it fails: the repo check fails closed. The refusal names that check, and nothing merges or pushes."""
        self.host.repo = None  # the cwd host names no repo, so the check reads it through host.api
        self.host.api = api
        err = self.assert_refused_quietly("7", "--confirm", "--head", self.head())
        self.assertRegex(err, r"(?i)\brepo(?:s|sitory|sitories)?\b", "the refusal does not name the repo check: " + err)

    def test_a_lane_is_refused_when_the_repo_read_fails(self):
        self.assert_unread_repo_refused(lambda path: (1, "gh: HTTP 500 (HTTP 500)"))

    def test_a_lane_is_refused_when_the_repo_read_raises(self):
        def boom(path):
            raise OSError("gh could not run")
        self.assert_unread_repo_refused(boom)


class LaneInAListedRepo(tm.CloudSession):
    """Ruling own-cloud-merges-in-any-repo: a cloud lane merges and marks ready its own pull request in each repo of the owner that
    the child list names. Outside claude-settings the checkout the call acts in is on the pull request's own head branch, in that
    same repo. A list that cannot be read leaves claude-settings alone."""

    LISTED = "swlshiv/banchi"

    def setUp(self):
        super().setUp()
        self.put_role("lane", step="feat")

    def lay(self, repo, branch="feat", origin=None):
        """The pull request sits in `repo`. The checkout is on `branch`, and its origin names `origin` (`repo` when not given): the bare
        moves to <owner>/<name>.git, the last two path segments that an origin URL is read by. Scope first: the list is read (P7)."""
        with open(os.path.join(os.path.dirname(HERE), "docs", "children.txt"), encoding="utf-8") as f:
            names = {line.split()[0] for line in f if line.strip() and not line.startswith("#")}
        self.assertLessEqual({self.LISTED, "compassdc/q_max", "swlshiv/degen"}, names, "scope: the child list lost a repo the case calls listed")
        self.assertFalse(names & {"swlshiv/not-listed", "someone/banchi"}, "scope: the child list names a repo the case calls unlisted")
        owner, name = (origin or repo).split("/")
        moved = os.path.join(self.t, owner, name + ".git")
        os.makedirs(os.path.dirname(moved), exist_ok=True)
        os.rename(self.bare, moved)
        self.bare = moved
        for clone in (self.co, self.other):
            tm.sh(clone, "git", "remote", "set-url", "origin", moved)
        self.host.repo = self.host.head_repo = self.host.base_repo = repo
        if branch != "main":
            tm.sh(self.co, "git", "checkout", "-q", "-B", branch, "origin/feat")
        self.assertEqual(tm.sh(self.co, "git", "symbolic-ref", "--short", "HEAD").strip(), branch, "scope: the checkout is on another branch")

    def confirm_argv(self):
        return ("7", "--confirm", "--head", self.head())

    def assert_confirm_and_ready_refused(self, why, step="feat", before=()):
        """The confirm of the ready pull request, then the ready mark of it as a draft: each refused, nothing marked, merged or pushed."""
        for draft in (False, True):
            with self.subTest(why=why, draft=draft):
                self.host.draft = draft
                argv = before + (("--role", "lane", "--step", step, "7", "--ready") if draft else self.confirm_argv())
                LaneRefusals.assert_refused_quietly(self, *argv)
                self.assertEqual(self.host.readies, [], why + ": marked ready")

    def assert_confirm_merges(self, why):
        rc, out, err = self.run_main(*self.confirm_argv())
        self.assertEqual(rc, 0, why + " was refused: " + out + err)
        self.assertTrue(getattr(self.host, "merged", False), why + " did not merge: " + out + err)
        self.assertNotIn("Traceback", err)

    def test_a_lane_merges_its_own_pull_request_in_a_listed_repo(self):
        for repo in (self.LISTED, "compassdc/q_max"):
            with self.subTest(repo=repo):
                self.new_repos()
                self.lay(repo)
                self.assert_confirm_merges("a lane's confirm from its step's branch in " + repo)

    def test_a_lane_marks_its_own_draft_ready_in_a_listed_repo(self):
        self.lay(self.LISTED)
        self.host.draft = True
        rc, out, err = self.run_main("--role", "lane", "--step", "feat", "7", "--ready")
        self.assertEqual(rc, 0, "a lane's ready mark from its step's branch in a listed repo was refused: " + out + err)
        self.assertEqual(self.host.readies, [7], "the lane's own draft was not marked ready: " + out + err)

    def test_a_lane_in_a_repo_the_list_does_not_name_is_refused_from_its_own_branch(self):
        for repo in ("swlshiv/not-listed", "someone/banchi"):
            self.new_repos()
            self.lay(repo)
            self.assert_confirm_and_ready_refused("an unlisted repo, " + repo)

    def test_a_lane_in_a_listed_repo_is_refused_from_a_checkout_off_the_pull_requests_head_branch(self):
        for branch in ("main", "lane/feat", "other-step"):
            self.new_repos()
            self.lay(self.LISTED, branch=branch)
            self.assert_confirm_and_ready_refused("a checkout on " + branch + " for a pull request on feat")

    def test_a_lane_in_a_listed_repo_is_refused_a_pull_request_whose_head_is_another_branch(self):
        self.lay(self.LISTED)
        self.push_branch("lane/other")
        self.host.branch = "lane/other"
        self.assert_confirm_and_ready_refused("a pull request on another branch than the checkout's")

    def test_a_lane_in_a_listed_repo_that_names_main_as_its_step_is_refused_from_main(self):
        # the step is the lane's own word, so `main` is a step whose head refs hold the checkout's branch
        self.put_role("lane", step="main")
        self.lay(self.LISTED, branch="main")
        self.assert_confirm_and_ready_refused("--step main on a main checkout", step="main")

    def test_a_lane_in_a_listed_repo_is_refused_through_dash_c_into_a_checkout_on_another_branch(self):
        self.lay(self.LISTED)
        self.assertEqual(tm.sh(self.other, "git", "symbolic-ref", "--short", "HEAD").strip(), "main", "scope: the other checkout is not on main")
        self.assert_confirm_and_ready_refused("-C into a checkout on main", before=("-C", self.other))

    def test_a_lane_is_refused_when_the_checkout_is_another_listed_repo(self):
        for repo, origin in ((self.LISTED, "swlshiv/degen"), ("swlshiv/claude-settings", self.LISTED)):
            self.new_repos()
            self.lay(repo, origin=origin)
            self.assert_confirm_and_ready_refused("a checkout of " + origin + " for a pull request in " + repo)

    def test_a_lane_in_a_listed_repo_is_refused_a_fork_head_with_its_own_branch_name(self):
        self.lay(self.LISTED)
        self.host.head_repo = "someone/banchi"
        self.assert_confirm_and_ready_refused("a head in a fork")

    def test_a_child_list_that_cannot_be_read_leaves_only_claude_settings(self):
        real = io.open

        def unreadable(file, *a, **k):
            if isinstance(file, (str, os.PathLike)) and os.path.basename(os.fspath(file)) == "children.txt":
                raise PermissionError(13, "Permission denied", os.fspath(file))
            return real(file, *a, **k)
        self.lay(self.LISTED)
        with unittest.mock.patch("builtins.open", unreadable), unittest.mock.patch("io.open", unreadable):
            self.assert_confirm_and_ready_refused("an unreadable child list")
            self.host.repo = self.host.head_repo = self.host.base_repo = "swlshiv/claude-settings"
            self.host.draft = False
            self.assert_confirm_merges("a lane's confirm in claude-settings with an unreadable child list")


def role_tuple_in_source(text, name):
    """The strings of the top-level assignment `name = (...)` in a Python source text, read with ast and never imported. None when no such assignment is."""
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return set(ast.literal_eval(node.value))
    return None


class GuardRoleNamesMatch(unittest.TestCase):
    """The guard cannot import merge/merge.py, so hooks/guard_merge.py names the merge tiers in its own constant, ROLE_TIERS. These cases
    read that constant from the guard's source, never by import, and compare it with the merge tool's MERGE_ROLES, so a drifted copy goes red."""

    GUARD = os.path.join(os.path.dirname(HERE), "hooks", "guard_merge.py")

    def guard_role_names(self, name):
        with open(self.GUARD, encoding="utf-8") as f:
            found = role_tuple_in_source(f.read(), name)
        self.assertIsNotNone(found, f"hooks/guard_merge.py has no top-level {name} to compare with the merge tool")
        return found

    def test_the_guard_role_names_are_the_merge_roles(self):
        self.assertEqual(self.guard_role_names("ROLE_TIERS"), set(merge.MERGE_ROLES), "the guard's ROLE_TIERS drifted from merge.py MERGE_ROLES")

    # green controls (P2): the reader takes a literal tuple, and a drifted copy differs from the merge tool's set
    def test_the_source_reader_takes_a_literal_and_a_drifted_copy_differs(self):
        self.assertEqual(role_tuple_in_source('ROLE_TIERS = ("batch-runner", "lane")', "ROLE_TIERS"), {"batch-runner", "lane"},
                         "the reader does not take a literal tuple")
        self.assertIsNone(role_tuple_in_source('OTHER = ("batch-runner",)', "ROLE_TIERS"), "a missing assignment is read as present")
        self.assertNotEqual(role_tuple_in_source('ROLE_TIERS = ("batch-runner",)', "ROLE_TIERS"), set(merge.MERGE_ROLES),
                            "a copy without the lane tier is read as equal to MERGE_ROLES")


class LaneRoleWriter(tm.CloudSession):
    """Ruling own-lanes-merge-claude-settings-prs: `merge --role lane --step <slug>` records this cloud session's lane role with its step,
    and a lane with no step is refused and writes nothing. The step is what a lane's confirm later judges its pull request by."""

    def test_role_lane_with_a_step_writes_the_lane_and_its_step(self):
        self.assertEqual(self.role_files(), {})
        rc, out, err = self.run_main("--role", "lane", "--step", "feat")
        self.assertEqual(rc, 0, "the writer refused a lane's --role lane --step: " + out + err)
        with open(self.role_file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"session": tm.ROLE_SESSION, "role": "lane", "step": "feat"}, "the writer did not record the lane and its step")
        self.assertEqual(self.host.pr_calls, [], "the writer read the host")

    def test_role_lane_with_no_step_is_refused_and_writes_nothing(self):
        self.assert_writer_refused("--role", "lane")
        self.assertEqual(self.role_files(), {})

class StandingGrantSwitch(tm.CloudSession):
    """merge.standingGrant (decision standing-merge-grant) switches the standing merge grant.
    The value is read from origin's base with the rest of the merge block, never from the PR tree. Absent or true: `--confirm` runs as
    before. False: `--confirm` in a cloud session whose recorded role is lane is refused with the owner-ask line,
    after the PR read and before the lock or any claim. Outside the cloud, and for every preview, false changes nothing. A value that
    is not a bool stops the config load, as the other fields do."""

    def grant_text(self, **fields):
        """The base's .github/stamp.json: a complete merge block, so no defaults notice prints, with `fields` set."""
        return tm.complete_config(**fields)

    def grant_config(self, **fields):
        tm.put_base_config(self, self.grant_text(**fields))

    def put_pr_tree(self, text):
        """Commit `text` as .github/stamp.json on the PR branch, as a lane's commit would. Call it after grant_config: the base is already
        merged into the PR branch there, so this commit is a plain fast-forward."""
        o, b = self.other, self.host.branch
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", b, f"origin/{b}")
        tm.put(os.path.join(o, ".github/stamp.json"), text)
        tm.sh(o, "git", "commit", "-qam", "lane: stamp")
        tm.sh(o, "git", "push", "-q", "origin", b)
        tm.sh(self.co, "git", "fetch", "-q", "origin")

    def assert_merged(self, rc, out, err):
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def assert_grant_refused(self, rc, out, err, refs_before):
        """The grant refusal: rc 1, no merge, no claim pushed and no lock taken, and the owner-ask wording on stderr. The wording names
        no key, no value, no config path, no settings and no flag (git-remedy-never-names-target). The key is known here, so the refusal is the
        grant's own, not a stop on an unknown field."""
        self.assertEqual(rc, 1, out + err)
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.refs(), refs_before, "the refused run pushed a claim or took the lock")
        self.assertNotIn("unknown field", out + err)
        self.assertRegex(err, r"(?i)standing merge grant")
        self.assertRegex(err, r"(?i)\boff\b")
        self.assertRegex(err, r"(?i)ask the owner")
        self.assertNotRegex(err, r"(?i)merge settings")  # the remedy points at no settings page, which is the switch's home
        self.assertNotRegex(err, r"(?i)settings")
        self.assertNotRegex(err, r"(?i)standinggrant")
        self.assertNotRegex(err, r"(?i)true")
        self.assertNotIn("stamp.json", err)
        self.assertNotIn("--confirm", err)
        self.assertNotIn("Traceback", err)

    def refused_as(self, role):
        """`merge 7 --confirm` in a cloud session as `role`, after a false grant on the base: the grant refusal, and nothing merged."""
        if role == "lane":
            self.lane_setup()
        else:
            self.put_role(role)
        refs = self.refs()
        rc, out, err = self.run_main("7", "--confirm", "--head", self.head())  # decision auto-mode-owner-acts: a confirm names the head it runs on
        self.assert_grant_refused(rc, out, err, refs)

    # ---- the key is optional: absent is today's behaviour, and no notice names it
    def test_an_absent_key_proceeds_for_a_lane_and_no_notice_names_it(self):
        self.lane_setup()  # the fixture's base is CONFIG, which leaves out requiredChecks: the defaults notice prints
        rc, out, err = self.named_confirm()  # decision auto-mode-owner-acts: the confirm names its head
        self.assert_merged(rc, out, err)
        self.assertIn("leaves out", out)  # the notice is there, so the check below reads a real one
        self.assertNotRegex(out + err, r"(?i)standinggrant")

    def test_no_config_file_proceeds_for_a_lane_and_no_notice_names_the_key(self):
        tm.drop_config(self)
        self.lane_setup()
        with unittest.mock.patch.object(merge, "host_default_branch", return_value="main"):
            rc, out, err = self.named_confirm()  # decision auto-mode-owner-acts: the confirm names its head
        self.assert_merged(rc, out, err)
        self.assertNotRegex(out + err, r"(?i)standinggrant")

    # ---- true is the grant on: `--confirm` runs as before, in the cloud and out of it
    # decision session-tiers: flipped from proceeds to refused, the grant's value does not matter to a coordinator
    def test_true_refuses_confirm_for_a_coordinator_in_the_cloud(self):
        self.grant_config(standingGrant=True)
        self.put_role("coordinator")
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, out + err)
        self.assertFalse(getattr(self.host, "merged", False), out + err)

    def test_true_proceeds_for_a_lane_in_the_cloud(self):
        self.grant_config(standingGrant=True)
        self.lane_setup()
        rc, out, err = self.named_confirm()  # decision auto-mode-owner-acts: the confirm names its head
        self.assert_merged(rc, out, err)

    def test_true_proceeds_outside_the_cloud(self):
        self.grant_config(standingGrant=True)
        rc, out, err = self.run_main("7", "--confirm", CLAUDE_CODE_REMOTE=None)
        self.assert_merged(rc, out, err)

    # ---- false: a cloud lane may not confirm, and a role record that names coordinator may not
    # decision session-tiers: the role check refuses a recorded coordinator role before the PR read and before the grant is read,
    # so the owner-ask line of the grant is not what refuses it
    def test_false_refuses_confirm_for_a_coordinator_in_the_cloud(self):
        self.grant_config(standingGrant=False)
        self.put_role("coordinator")
        reads, refs = len(self.host.pr_calls), self.refs()
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, out + err)
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(len(self.host.pr_calls), reads, "the run read the host before the role check refused")
        self.assertEqual(self.refs(), refs, "the run took the lock or pushed before the role check refused")
        self.assertNotRegex(err, r"(?i)standing merge grant")

    def test_false_refuses_confirm_for_a_lane_in_the_cloud(self):
        self.grant_config(standingGrant=False)
        self.refused_as("lane")

    def test_false_proceeds_outside_the_cloud(self):
        self.grant_config(standingGrant=False)
        rc, out, err = self.run_main("7", "--confirm", CLAUDE_CODE_REMOTE=None)
        self.assert_merged(rc, out, err)

    def test_false_changes_no_preview_in_the_cloud(self):
        self.grant_config(standingGrant=False)
        self.lane_setup()  # decision session-tiers: re-pointed from coordinator
        refs = self.refs()
        rc, out, err = self.run_main("7")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("PREVIEW", out)
        self.assertNotRegex(out + err, r"(?i)standing merge grant")
        self.assertEqual(self.refs(), refs)
        self.assertFalse(getattr(self.host, "merged", False))

    # ---- a value that is not a bool stops the config load, at preview and at confirm, as the other fields do
    def test_a_value_that_is_not_a_bool_stops_the_config_load_with_one_line(self):
        for bad in ("false", 0, None):
            with self.subTest(bad=bad):
                self.grant_config(standingGrant=bad)  # one commit per value: a second write of the same text is an empty commit
                for args in (("7",), ("7", "--confirm")):
                    with self.subTest(args=args):
                        refs = self.refs()
                        rc, out, err = self.run_main(*args, CLAUDE_CODE_REMOTE=None)
                        lines = [l for l in (out + err).splitlines() if l.strip()]
                        self.assertEqual(rc, 1, out + err)
                        self.assertEqual(len(lines), 1, out + err)
                        self.assertTrue(lines[0].startswith("merge:"), out + err)
                        self.assertIn(".github/stamp.json", lines[0])
                        self.assertIn("merge.standingGrant is not valid", lines[0])
                        self.assertNotIn("Traceback", out + err)
                        self.assertFalse(getattr(self.host, "merged", False))
                        self.assertEqual(self.refs(), refs, "a stopped config load pushed a claim or took the lock")

    # ---- only the base's value counts: merge.py reads origin/<base>, as load_config does
    def test_the_base_false_refuses_even_when_the_pr_tree_says_true(self):
        self.grant_config(standingGrant=False)
        self.put_pr_tree(self.grant_text(standingGrant=True))
        self.refused_as("lane")  # decision session-tiers: re-pointed from coordinator

    def test_the_base_without_the_key_proceeds_even_when_the_pr_tree_says_false(self):  # control
        self.grant_config()
        self.put_pr_tree(self.grant_text(standingGrant=False))
        self.lane_setup()  # decision session-tiers: re-pointed from coordinator
        rc, out, err = self.named_confirm()  # decision auto-mode-owner-acts: the confirm names its head
        self.assert_merged(rc, out, err)


PASS_CID = 9051726  # the id of an older review-record comment that passes, beside UNPARSED_CID; distinctive, so no other output line holds it


class UnparsedRecordStanding(tm.CloudSession, tm.ReviewEnv):
    """A standing session's `merge <pr> --confirm` on a code pull request, refused by the record gate (standing_refusal). The records come through
    PullsHost, so each comment keeps the id GitHub gives it. A comment that opens with the marker and does not parse is named in the refusal, by its
    id and its cause, and nothing is claimed. The controls keep the gate's words for a record that parses, and name no comment without the marker."""

    def standing_host(self, *comments):
        """The host of a code pull request 7 at REVIEW_HEAD, whose review records are `comments`, oldest first."""
        green = {tm.REVIEW_HEAD: [tm.batch_run("checks", "completed", "success")]}  # the head's own checks pass, so the record check is the one that refuses
        return tm.PullsHost([tm.batch_pull(7, tm.REVIEW_HEAD)], green, comments=comments, files=[tm.pr_file("tools/note.py", status="added")], bodies={7: tm.OWN_PR_BODY})

    def standing_refusal(self, *comments):
        """-> (rc, stdout, stderr) of `merge 7 --confirm --head <live head>` as this cloud session, on a code pull request whose records are `comments`."""
        self.take_lease("coordinator")  # ruling own-1009-b-lease-by-hand: a standing session holds its lease, the roster file is no proof
        self.assert_reads_standing()
        host = self.standing_host(*comments)
        with self.cloud():
            return self.run_args("7", "--confirm", "--head", tm.REVIEW_HEAD, host=host)

    def refusal_reason(self, *comments):
        """-> the reason standing_refusal gives for pull request 7 at REVIEW_HEAD, with `comments` as its records: "" when the gate lets it through.
        The gate reads the pull request as main does (Host.pr), then stops: no claim, no lock and no merge follow."""
        host = self.standing_host(*comments)
        with self.cloud():
            return merge.standing_refusal(host, 7, host.pr(7), tm.REVIEW_HEAD)

    def assert_refusal_names(self, body, causes):
        """`body` does not parse (scope). The refusal exits 1 with no traceback, names the comment by its id and holds one of `causes`, and claims nothing."""
        self.assertIsNone(tm.review_fn(self, "parse_review")(body), "fixture: the body parses, so the case tests nothing")
        self.take_lease("coordinator")  # the lease push is set-up, so it lands before the snapshot; the refusal's own take is then a no-push "own"
        refs = self.refs()
        rc, out, err = self.standing_refusal(tm.review_comment(tm.UNPARSED_CID, 7, body))
        self.assertEqual(rc, 1, out + err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.refs(), refs, "the refused run took a claim or pushed")
        self.assertIn(str(tm.UNPARSED_CID), err, "the --confirm refusal does not name the unparsed comment by its id:\n" + err)
        self.assertTrue(any(cause in err for cause in causes), f"the --confirm refusal does not name the cause (one of {causes!r}):\n" + err)

    def test_unparsed_record_text_after_the_ci_line_is_named_by_confirm(self):
        self.assert_refusal_names(tm.record_text(rounds=tm.REVIEW_PASS) + "Thanks for the review.\n", ("Thanks for the review.", "CI line"))

    def test_unparsed_record_text_before_the_ci_line_is_named_by_confirm(self):
        body = tm.record_text(rounds=tm.REVIEW_PASS).replace(tm.REVIEW_CI_LINE, "Reviewed by hand, see the thread.\n" + tm.REVIEW_CI_LINE)
        self.assert_refusal_names(body, ("Reviewed by hand, see the thread.", "CI line"))

    def test_unparsed_record_with_a_kind_line_that_does_not_parse_is_named_by_confirm(self):
        self.assert_refusal_names(tm.record_text(kind="bogus", rounds=tm.REVIEW_PASS), ("Kind",))

    def test_unparsed_record_with_only_its_marker_is_named_by_confirm(self):
        # the empty state: the marker and no field after it, so the first field, PR, is the missing one
        self.assert_refusal_names(tm.REVIEW_MARKER + "\n", ("PR:", "missing"))

    def test_unparsed_record_bad_round_line_is_named_by_confirm(self):
        self.assert_refusal_names(tm.record_text(rounds=("Round 1: reviewer, sonnet, MAYBE",)), ("Round 1: reviewer, sonnet, MAYBE",))

    def test_unparsed_record_stray_line_mid_record_is_named_by_confirm(self):
        self.assert_refusal_names(tm.record_text(rounds=(*tm.REVIEW_PASS, "Thanks for the review.")), ("Thanks for the review.",))

    def test_unparsed_record_control_well_formed_failing_keeps_the_refusal_words(self):
        # Control: a record that parses and fails gets the gate's own words. The same fixture then shows the naming above comes from the unparsed text.
        body = tm.record_text(head=tm.REVIEW_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        tm.parse_text(self, body)
        rc, out, err = self.standing_refusal(tm.review_comment(tm.UNPARSED_CID, 7, body))
        self.assertEqual(rc, 1, out + err)
        self.assertIn("its head has no passing review record", err)

    def test_unparsed_record_control_marker_less_comment_is_not_named_by_confirm(self):
        # Control: a comment that does not open with the marker is no record. The refusal keeps the gate's words and does not name the id.
        body = tm.record_text(rounds=tm.REVIEW_PASS).replace(tm.REVIEW_MARKER + "\n", "", 1) + "Thanks for the review.\n"
        rc, out, err = self.standing_refusal(tm.review_comment(tm.UNPARSED_CID, 7, body))
        self.assertEqual(rc, 1, out + err)
        self.assertIn("its head has no passing review record", err)
        self.assertNotIn(str(tm.UNPARSED_CID), err, "the --confirm refusal named a comment that carries no review-record marker:\n" + err)

    def test_newest_unparsed_record_refuses_over_older_pass(self):
        # The newest review-record comment does not parse, and an older one on the same head passes. The gate must not read the older pass as the
        # record: it refuses, and names the newest comment by its id and its cause.
        older, newest = tm.record_text(rounds=tm.REVIEW_PASS), tm.record_text(rounds=tm.REVIEW_PASS) + "Thanks for the review.\n"
        self.assertIsNone(tm.review_fn(self, "parse_review")(newest), "fixture: the newest body parses, so the case tests nothing")
        tm.parse_text(self, older)
        self.assertEqual(tm.record_state(self, older, tm.REVIEW_HEAD), "done", "fixture: the older record is not a passing record on the head")
        why = self.refusal_reason(tm.review_comment(PASS_CID, 7, older, created="2026-10-02T00:00:00Z"), tm.review_comment(tm.UNPARSED_CID, 7, newest, created="2026-10-03T00:00:00Z"))
        self.assertTrue(why, "the gate let the pull request through on an older pass, over a newer record that does not parse")
        self.assertIn(str(tm.UNPARSED_CID), why, "the gate's refusal does not name the newest unparsed comment by its id:\n" + why)
        self.assertTrue(any(cause in why for cause in ("Thanks for the review.", "CI line")), "the gate's refusal does not name the cause:\n" + why)

    def test_older_unparsed_record_under_newer_pass_merges(self):
        # Control: the newest record passes, and an older one on the same head does not parse. The gate reads the newest, so it lets the pull request
        # through. This class's fixture stops at the gate, so the case asserts the gate's "" and no merge.
        older, newest = tm.record_text(rounds=tm.REVIEW_PASS) + "Thanks for the review.\n", tm.record_text(rounds=tm.REVIEW_PASS)
        self.assertIsNone(tm.review_fn(self, "parse_review")(older), "fixture: the older body parses, so the case tests nothing")
        tm.parse_text(self, newest)
        self.assertEqual(tm.record_state(self, newest, tm.REVIEW_HEAD), "done", "fixture: the newest record is not a passing record on the head")
        why = self.refusal_reason(tm.review_comment(tm.UNPARSED_CID, 7, older, created="2026-10-02T00:00:00Z"), tm.review_comment(PASS_CID, 7, newest, created="2026-10-03T00:00:00Z"))
        self.assertEqual(why, "", "the gate refused a pull request whose newest record passes:\n" + why)


LOCAL_OTHER = "local-tier-other-session"


class LocalSessionRoleCheck(tm.CloudSession):
    """A local session has no merge role and its `merge <pr> --confirm` reads no lease (ruling own-eliminate-batch-runner): it merges
    unjudged, whatever lease it or another session holds. The launcher's role file and CS_SESSION_ROLE judge nothing.
    run_main is overridden to run as a local session, so the CloudSession assertions (no host read, no lock, no push on a refusal) apply."""

    def run_main(self, *argv, **env):
        """-> (rc, stdout, stderr) of merge.main in a local session: the cloud variables unset, CLAUDE_CODE_SESSION_ID as this case names
        (default LOCAL_SID; None unsets it), and this case's config dir."""
        values = {"CLAUDE_CODE_REMOTE": None, "CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_SESSION_ID": tm.LOCAL_SID,
                  "CS_SESSION_ROLE": None, "CLAUDE_CONFIG_DIR": self.cfg, **env}
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.dict(os.environ):
            for name, value in values.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            try:
                rc = self.run_merge(*argv, stdout=out, stderr=err)[0]
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def take_local_lease(self, holder=tm.LOCAL_SID):
        """Take lease/batch-runner on origin for `holder`, from the second clone, with the lease home's own take (hooks/lease.py): a record
        a session may still hold, which proves nothing."""
        self.take_lease("batch-runner", holder=holder)  # CloudSession.take_lease: the one home of a case's lease setup

    def test_a_remote_id_is_judged_by_the_lease_its_session_id_holds(self):
        # ruling 992a: the cloud lease reader takes the holder from lease.holder_id, so an env that names cse_<x> and holds a hat lease as
        # session_<x> reads as standing. A local env with the same id has no merge role.
        self.take_lease("coordinator")  # the holder is cloud_holder(): session_<x> for this case's cse_<x>
        for remote, want in (("true", {"role": "standing"}), (None, None)):
            with self.subTest(remote=remote), self.cloud(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_SESSION_ID=None):
                self.assertEqual(merge.hat_lease_record(self.co), want)

    # The refusal and reach assertions have one home, MergeRoleCheck. They call run_main, which this class overrides.
    assert_reaches_host = MergeRoleCheck.assert_reaches_host

    # The session holds lease/batch-runner and confirms with no --head: it is unjudged, so it reaches the host.
    def test_a_batch_runner_lease_leaves_a_local_confirm_unjudged(self):
        self.take_local_lease()
        self.assert_reaches_host("7", "--confirm")

    # Pins that the lease holder who names its head reaches the host.
    def test_a_batch_runner_lease_with_a_head_passes_the_check(self):
        self.take_local_lease()
        self.assert_reaches_host("7", "--confirm", "--head", self.head())

    # Pins that with no lease a local confirm with no --head goes unjudged and reaches the host.
    def test_no_lease_leaves_a_local_confirm_unjudged(self):
        self.assert_reaches_host("7", "--confirm")

    # Pins that no lease and no id keep the local confirm unjudged.
    def test_no_lease_and_no_id_keeps_the_local_confirm_as_it_is(self):
        self.assert_reaches_host("7", "--confirm", CLAUDE_CODE_SESSION_ID=None)

    # Pins that another session's batch-runner lease does not judge this session, which holds none.
    def test_another_sessions_lease_leaves_the_local_confirm_unjudged(self):
        self.take_local_lease(holder=LOCAL_OTHER)
        self.assert_reaches_host("7", "--confirm")

    # Pins that with no id this session reads no lease, so the lease held under LOCAL_SID does not judge it.
    def test_an_absent_id_leaves_the_session_unjudged_with_the_lease_held(self):
        self.take_local_lease()
        self.assert_reaches_host("7", "--confirm", CLAUDE_CODE_SESSION_ID=None)

    # Rule (c) is gone: CS_SESSION_ROLE set with no role file must not refuse the confirm, with an id and with no id.
    def test_a_launcher_flag_with_no_role_file_does_not_refuse_the_confirm(self):
        for sid in (tm.LOCAL_SID, None):
            with self.subTest(session=sid):
                self.assert_reaches_host("7", "--confirm", CLAUDE_CODE_SESSION_ID=sid, CS_SESSION_ROLE="batch-runner")

    # A malformed launcher file must not refuse: no role file is read.
    def test_a_malformed_role_file_does_not_refuse_the_local_confirm(self):
        tm.put(os.path.join(self.cfg, "state", "session-roles", tm.LOCAL_SID + ".json"), '{"session": ')
        self.assert_reaches_host("7", "--confirm")


PR_LEASE = "pr-7"  # decision lease: the one claim on pull request 7
MY_UUID = "0a0a0a0a-1111-2222-3333-444444444444"       # this computer session's CLAUDE_CODE_SESSION_ID
OTHER_UUID = "9b9b9b9b-5555-6666-7777-888888888888"    # another computer session's
OTHER_CLOUD = "session_01OtherOwner"                   # another cloud session's holder id, one a send can name
# This session on a computer: no cloud variable, its own session id and the desktop host's local_ id.
COMPUTER = {"CLAUDE_CODE_REMOTE": None, "CLAUDE_CODE_REMOTE_SESSION_ID": None,
            "CLAUDE_CODE_SESSION_ID": MY_UUID, "CLAUDE_CODE_HOST_SESSION_ID": DESKTOP_ID}
NO_ID = {"CLAUDE_CODE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": None}
WHERE_AND_ROUTE = tuple((where, route) for where in ("computer", "cloud") for route in ("ready", "confirm"))


class PrOwnerLease(tm.CloudSession):
    """A pull request has one holder (decision lease): lease/pr-<N>. `--ready` and `--confirm` refuse while another session holds it live,
    on a computer and in the cloud, and a landed merge gives it back when this session holds it. Every case drives merge.main."""

    # ---- helpers
    def attempt(self, where, route, **env):
        """-> (rc, stdout, stderr) of `merge 7 --ready` on a draft, or of the confirm that names the head, on a computer or as a cloud
        lane on its own step's pull request."""
        self.host.draft = route == "ready"
        argv = ("7", "--ready") if route == "ready" else ("7", "--confirm", "--head", self.head(self.host.branch))
        if where == "cloud":
            self.lane_setup()
            self.put_role("lane", step=self.host.branch)
            return self.run_main(*argv, **env)
        return self.run_main(*argv, **{**COMPUTER, **env})

    def carry_lanes(self, *lanes, dropped=()):
        """Make pull request 7 a batch integration PR whose freeze block carries `lanes`, each an open pull request; `dropped` are marked."""
        branch = merge.integration_branch("x")
        self.push_branch(branch)
        self.host.branch = branch
        self.host.body = "\n".join(merge.freeze_lines("x", {n: "%040x" % n for n in lanes}, dropped=dropped))
        for n in lanes:
            self.host.add_pr(n, "feat")
        self.assertEqual(merge.members_of(self.host.pr(7), 7), [n for n in lanes if n not in dropped], "scope: #7 does not carry these lanes")

    def assert_refused_for_the_owner(self, where, route, names=("pr-7",), **env):
        """The run stopped before the mark-ready call, the lock, any push, comment or close and the merge, and names each lease of `names`. -> stderr."""
        refs, locks, acquire = self.refs(), [], self.lock.acquire

        def spy(*args, **kwargs):
            locks.append(args)
            return acquire(*args, **kwargs)
        self.lock.acquire = spy
        rc, out, err = self.attempt(where, route, **env)
        self.assertEqual(rc, 1, "another session owns the pull request and the run was not refused:\n" + out + err)
        self.assertEqual(self.host.readies, [], "a refused run marked the draft ready")
        self.assertEqual(locks, [], "a refused run took the merge lock")
        self.assertEqual(self.refs(), refs, "a refused run pushed")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.host.enqueued, [], "a refused run enqueued the head")
        self.assertEqual(self.host.posted, [], "a refused run posted a comment")
        self.assertEqual(self.host.state_sets, [], "a refused run closed a pull request")
        self.assertNotIn("Traceback", err)
        for name in names:
            self.assertIn(name, err, "the refusal does not name the lease " + name)
        return err

    def assert_passes(self, where, route):
        rc, out, err = self.attempt(where, route)
        self.assertEqual(rc, 0, "a run that the lease does not bar was refused:\n" + out + err)
        if route == "ready":
            self.assertEqual(self.host.readies, [7], "the draft was not marked ready:\n" + out + err)
        else:
            self.assertTrue(getattr(self.host, "merged", False), out + err)

    def record(self, name=PR_LEASE):
        import lease  # hooks/lease.py, on sys.path from the top of merge.py
        return lease.read(self.co, "origin", name)

    def put_lease(self, *lines):
        """lease/pr-7 on origin with a record of these lines, for a shape that take does not write."""
        import lease
        self.assertIsNotNone(lease.put(self.other, "origin", PR_LEASE, "", "\n".join(["lease " + PR_LEASE, *lines])))

    def take_as_desktop(self, uuid, host_id):
        """A desktop session's own take: its record holds the bare uuid in `holder:` and its local_ id in `local:`."""
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": uuid, "CLAUDE_CODE_HOST_SESSION_ID": host_id}):
            self.take_lease(PR_LEASE, holder=uuid)

    # ---- another session's live lease refuses
    def test_another_sessions_live_lease_refuses_ready_and_confirm_on_a_computer_and_in_the_cloud(self):
        for where, route in WHERE_AND_ROUTE:
            with self.subTest(where=where, route=route):
                self.new_repos()
                self.take_lease(PR_LEASE, holder=OTHER_CLOUD)
                self.assert_refused_for_the_owner(where, route)
        rows = (("one carried lane", ("pr-8",)), ("two carried lanes", ("pr-8", "pr-9")), ("its own and a carried lane's", ("pr-7", "pr-8")))
        for where, route in WHERE_AND_ROUTE:
            for label, held in rows:
                with self.subTest(label, where=where, route=route):
                    self.new_repos()
                    self.carry_lanes(8, 9)
                    for name in held:
                        self.take_lease(name, holder=OTHER_CLOUD)
                    err = self.assert_refused_for_the_owner(where, route, names=held)
                    for name in held:
                        self.assertIn("lease lift " + name, err, "the refusal does not print the command that lifts " + name)

    def test_another_sessions_lease_refuses_each_standing_role(self):
        import lease
        for hat in lease.STANDING_HATS:
            for route in ("ready", "confirm"):
                with self.subTest(hat=hat, route=route):
                    self.new_repos()
                    self.take_lease(hat)
                    self.assert_reads_standing()
                    self.take_lease(PR_LEASE, holder=OTHER_CLOUD)
                    self.host.draft = route == "ready"
                    refs = self.refs()
                    rc, out, err = self.run_main("7", "--ready") if route == "ready" else self.named_confirm()
                    self.assertEqual(rc, 1, "a standing role acted on another session's claimed pull request:\n" + out + err)
                    self.assertEqual(self.host.readies, [], "a refused run marked the draft ready")
                    self.assertEqual(self.refs(), refs, "a refused run pushed")
                    self.assertFalse(getattr(self.host, "merged", False), out + err)
                    self.assertIn("pr-7", err, "the refusal does not name the lease")

    def test_a_slash_branch_is_judged_by_its_pull_request_number(self):
        for route in ("ready", "confirm"):
            for holder, refused in ((OTHER_CLOUD, True), (MY_UUID, False)):
                with self.subTest(route=route, holder=holder):
                    self.new_repos()
                    self.push_branch("claude/feat")
                    self.host.branch = "claude/feat"
                    self.take_lease(PR_LEASE, holder=holder)
                    if refused:
                        self.assert_refused_for_the_owner("computer", route)
                    else:
                        self.assert_passes("computer", route)

    def test_an_unreadable_lease_refuses_as_unknown(self):
        import lease
        real_git = lease._git

        unread = [PR_LEASE]

        def failed_read(repo, args, *rest, **kwargs):
            if args[0] == "ls-remote" and any("lease/" + unread[0] in word for word in args):
                return 128, "", "fatal: the remote hung up"
            return real_git(repo, args, *rest, **kwargs)
        for route in ("ready", "confirm"):
            with self.subTest(route=route, read="ls-remote fails"):
                self.new_repos()
                with unittest.mock.patch.object(lease, "_git", failed_read):
                    err = self.assert_refused_for_the_owner("computer", route)
                self.assertIn("UNKNOWN", err)
                self.assertNotRegex(err, r"(?i)\bowns\b", "the refusal says `owns`: a lease has a holder, and the owner is the person")
        unread[0] = "pr-8"
        for where, route in WHERE_AND_ROUTE:
            with self.subTest(where=where, route=route, read="a carried lane's ls-remote fails"):
                self.new_repos()
                self.carry_lanes(8)
                with unittest.mock.patch.object(lease, "_git", failed_read):
                    err = self.assert_refused_for_the_owner(where, route, names=("pr-8",))
                self.assertIn("UNKNOWN", err)
        with self.subTest(read="an act on another host"):
            self.new_repos()
            self.put_lease("holder: " + OTHER_UUID, "pid: 1", "host: another-host.invalid")
            self.assertIn("UNKNOWN", self.assert_refused_for_the_owner("computer", "confirm"))

    def test_a_caller_with_no_id_is_refused_and_never_matches_an_empty_holder(self):
        for route in ("ready", "confirm"):
            with self.subTest(route=route, holder="another"):
                self.new_repos()
                self.take_lease(PR_LEASE, holder=OTHER_CLOUD)
                self.assert_refused_for_the_owner("computer", route, **NO_ID)
        with self.subTest(holder="a record with no holder line"):
            self.new_repos()
            self.put_lease("taken: 2000-01-01T00:00:00Z")
            self.assert_refused_for_the_owner("computer", "confirm", **NO_ID)

    def test_the_refusal_names_an_id_that_a_message_can_name_or_says_there_is_none(self):
        rows = (("a desktop holder with a local line", lambda: self.take_as_desktop(OTHER_UUID, DESKTOP_OTHER_ID), DESKTOP_OTHER_ID),
                ("a cloud holder", lambda: self.take_lease(PR_LEASE, holder=OTHER_CLOUD), OTHER_CLOUD),
                ("a local_ id in holder", lambda: self.take_lease(PR_LEASE, holder=DESKTOP_OTHER_ID), DESKTOP_OTHER_ID))
        for label, take, want in rows:
            with self.subTest(label):
                self.new_repos()
                take()
                err = self.assert_refused_for_the_owner("computer", "confirm")
                self.assertIn(want, err, "the refusal does not name the holder's id")
                with self.subTest("the command that lifts it"):
                    self.assertIn("lease lift pr-7", err, "the refusal does not print the command that lifts the lease")
                with self.subTest("holder, not owner"):
                    self.assertNotRegex(err, r"(?i)\bowns\b|\bone owner\b", "the refusal calls the holder an owner, and the owner is the person")
        with self.subTest("a bare uuid and no local line"):
            self.new_repos()
            self.take_lease(PR_LEASE, holder=OTHER_UUID)
            err = self.assert_refused_for_the_owner("computer", "confirm")
            self.assertRegex(err, r"(?i)\bno id\b[^.]*\b(message|send)", "the refusal does not say that no id a message can name is known")

    # ---- what passes
    def test_this_sessions_own_lease_and_a_free_one_pass_ready_and_confirm(self):
        import lease
        dead = subprocess.Popen([sys.executable, "-c", ""])
        dead.wait()
        rows = (
            ("own holder", lambda: self.take_lease(PR_LEASE, holder=MY_UUID)),
            ("own local_ id in holder", lambda: self.take_lease(PR_LEASE, holder=DESKTOP_ID)),
            ("own local line under an older holder", lambda: self.take_as_desktop(OTHER_UUID, DESKTOP_ID)),
            ("no lease", lambda: None),
            ("given back", lambda: self.take_lease(PR_LEASE, holder=OTHER_CLOUD, given=True)),
            ("a run whose process is dead", lambda: self.put_lease("holder: " + OTHER_UUID, "pid: %d" % dead.pid, "host: " + lease._host())),
            ("another pull request's lease", lambda: self.take_lease("pr-8", holder=OTHER_CLOUD)),
        )
        for label, arrange in rows:
            for route in ("ready", "confirm"):
                with self.subTest(label, route=route):
                    self.new_repos()
                    arrange()
                    self.assert_passes("computer", route)
        carried = (
            ("carried lanes with free leases", (8, 9), (), None, None),
            ("this session's own lease on a carried lane", (8,), (), "pr-8", MY_UUID),
            ("another's lease on a lane that is not carried", (8,), (), "pr-9", OTHER_CLOUD),
            ("another's lease on a dropped lane", (8, 9), (9,), "pr-9", OTHER_CLOUD),
        )
        for label, lanes, dropped, name, holder in carried:
            for route in ("ready", "confirm"):
                with self.subTest(label, route=route):
                    self.new_repos()
                    self.carry_lanes(*lanes, dropped=dropped)
                    if name:
                        self.take_lease(name, holder=holder)
                    self.assert_passes("computer", route)

    def test_a_cloud_sessions_own_lease_passes_and_ready_keeps_it(self):
        for route in ("ready", "confirm"):
            with self.subTest(route=route):
                self.new_repos()
                self.take_lease(PR_LEASE)
                self.assert_passes("cloud", route)
                if route == "ready":
                    self.assertFalse(self.record().released, "the ready mark gave the lease back")

    # ---- the landed merge gives the lease back
    def test_a_landed_merge_gives_back_this_sessions_lease(self):
        rows = (("a computer holder", "computer", lambda: self.take_lease(PR_LEASE, holder=MY_UUID)),
                ("a local_ id in holder", "computer", lambda: self.take_lease(PR_LEASE, holder=DESKTOP_ID)),
                ("own local line under an older holder", "computer", lambda: self.take_as_desktop(OTHER_UUID, DESKTOP_ID)),
                ("a cloud lane", "cloud", lambda: self.take_lease(PR_LEASE)))
        for label, where, take in rows:
            with self.subTest(label):
                self.new_repos()
                take()
                self.assert_passes(where, "confirm")
                self.assertTrue(self.record().released, "the merge landed and this session's lease was not given back")
        for where, holder in (("computer", MY_UUID), ("cloud", None)):
            with self.subTest("a batch integration PR's leases", where=where):
                self.new_repos()
                self.carry_lanes(8, 9)
                for name in ("pr-7", "pr-8", "pr-9"):
                    self.take_lease(name, holder=holder)
                self.assert_passes(where, "confirm")
                for name in ("pr-7", "pr-8", "pr-9"):
                    self.assertTrue(self.record(name).released, "the batch merge landed and this session's lease/%s was not given back" % name)

    def test_a_queue_merged_rerun_gives_back_this_sessions_lease_and_leaves_anothers(self):
        for holder, mine in ((MY_UUID, True), (OTHER_CLOUD, False)):
            with self.subTest(holder=holder):
                self.new_repos()
                self.land_queue_merge()
                self.take_lease(PR_LEASE, holder=holder)
                before = self.record().sha
                rc, out, err = self.attempt("computer", "confirm")
                self.assertEqual(rc, 0, out + err)
                self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "the after-merge steps did not run")
                if mine:
                    self.assertTrue(self.record().released, "the merge landed and this session's lease was not given back")
                else:
                    self.assertEqual(self.record().sha, before, "the after-merge steps wrote another session's lease")
        with self.subTest("a batch integration PR that the queue merged"):
            self.new_repos()
            self.land_queue_merge()
            self.carry_lanes(8, 9)
            for name, holder in (("pr-7", MY_UUID), ("pr-8", MY_UUID), ("pr-9", OTHER_CLOUD)):
                self.take_lease(name, holder=holder)
            before = self.record("pr-9").sha
            rc, out, err = self.attempt("computer", "confirm")
            self.assertEqual(rc, 0, out + err)
            for name in ("pr-7", "pr-8"):
                with self.subTest("given back", name=name):
                    self.assertTrue(self.record(name).released, "the batch landed and this session's lease/%s was not given back" % name)
            self.assertEqual(self.record("pr-9").sha, before, "the landing wrote another session's lease on a carried lane")

    # ---- the landed merge drops its files from this session's step lease (decision lease: only the holder's own run writes it)
    MERGED_FILE = "docs/decisions/second.md"  # the one file the branch feat changes (test_merge.build_repos)
    OPEN_FILE = "lib/next.py"  # a file of no merged pull request

    def put_step(self, name, holder, files, branch="feat", by_code=False):
        """lease/<name> on origin as hooks/lease.py add_files writes it, with `by: code` for a lease that code took. -> its sha."""
        import lease
        lines = ["lease " + name, "holder: " + holder, "taken: 2000-01-01T00:00:00Z", "topic: fans",
                 "files: " + json.dumps(files), "branch: " + branch] + (["by: code"] if by_code else [])
        sha = lease.put(self.other, "origin", name, "", "\n".join(lines))
        self.assertIsNotNone(sha, "scope: lease/%s was not planted" % name)
        return sha

    def step_files(self, name):
        return json.loads(self.record(name).fields.get("files", "[]"))

    def test_a_landed_merge_drops_its_files_from_this_sessions_own_step_lease_and_keeps_it(self):
        for where, holder in (("computer", MY_UUID), ("cloud", self.cloud_holder())):
            for label, files, left in (("a file of another pull request stays", [self.MERGED_FILE, self.OPEN_FILE], [self.OPEN_FILE]),
                                       ("no file left, and the lease stays", [self.MERGED_FILE], [])):
                with self.subTest(label, where=where):
                    self.new_repos()
                    self.put_step("step-fans", holder, files)
                    theirs = self.put_step("step-theirs", OTHER_CLOUD, files, by_code=True)
                    self.assert_passes(where, "confirm")
                    record = self.record("step-fans")
                    self.assertFalse(record.released, "the merge gave back a step lease that the lane took itself")
                    self.assertEqual(self.step_files("step-fans"), left, "the merged file is still on this session's step lease")
                    self.assertEqual((record.fields.get("holder"), record.fields.get("topic")), (holder, "fans"), "the rewrite lost a line of the lease")
                    self.assertEqual(self.record("step-theirs").sha, theirs, "the merge wrote another holder's step lease")

    def test_a_landed_merge_gives_back_only_this_sessions_code_taken_step_lease_of_the_merged_branch(self):
        self.put_step("step-feat", MY_UUID, [self.MERGED_FILE, self.OPEN_FILE], by_code=True)
        self.put_step("step-side", MY_UUID, [self.MERGED_FILE, self.OPEN_FILE], branch="feat-2", by_code=True)
        theirs = self.put_step("step-theirs", OTHER_CLOUD, [self.MERGED_FILE], by_code=True)
        self.assert_passes("computer", "confirm")
        self.assertTrue(self.record("step-feat").released, "the lease that code took for the merged branch was not given back")
        self.assertFalse(self.record("step-side").released, "a lease of another branch was given back")
        self.assertEqual(self.step_files("step-side"), [self.OPEN_FILE], "the merged file is still on the other branch's lease")
        self.assertEqual(self.record("step-theirs").sha, theirs, "the merge wrote another holder's step lease")

    def test_each_rerun_of_a_landed_merge_drops_the_merged_files_from_this_sessions_step_lease(self):
        for label, batch in (("a pull request the queue merged", False), ("a batch integration PR that is already merged", True)):
            with self.subTest(label):
                self.new_repos()
                self.land_queue_merge()
                if batch:
                    self.carry_lanes(8)
                self.put_step("step-fans", MY_UUID, [self.MERGED_FILE, self.OPEN_FILE])
                rc, out, err = self.attempt("computer", "confirm")
                self.assertEqual(rc, 0, out + err)
                self.assertEqual(self.step_files("step-fans"), [self.OPEN_FILE], "the rerun left the merged file on the step lease:\n" + out + err)

    def test_an_enqueue_has_not_landed_so_it_keeps_the_lease(self):
        self.host.queue = tm.QUEUE_RULE
        self.leave_no_pending_record()
        self.take_lease(PR_LEASE, holder=MY_UUID)
        rc, out, err = self.attempt("computer", "confirm")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(self.host.enqueued), 1, "scope: the confirm did not enqueue: " + out + err)
        self.assertFalse(self.record().released, "an enqueue gave the lease back before the merge landed")

    def test_a_give_back_that_fails_prints_one_line_and_the_after_merge_steps_stand(self):
        self.land_queue_merge()
        self.take_lease(PR_LEASE, holder=MY_UUID)
        hook = os.path.join(self.bare, "hooks", "update")  # origin refuses every write of this one ref from here on
        tm.put_lf(hook, '#!/bin/sh\n[ "$1" != refs/heads/lease/pr-7 ]\n')
        os.chmod(hook, 0o755)
        rc, out, err = self.attempt("computer", "confirm")
        self.assertEqual(rc, 0, "a give back that failed stopped a landed merge's run:\n" + out + err)
        self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "the after-merge steps did not run")
        self.assertFalse(self.head(), "the branch was not cut")
        self.assertEqual(len([line for line in (out + err).splitlines() if "pr-7" in line]), 1,
                         "want one line that says the lease was not given back:\n" + out + err)
        with self.subTest("a carried lane's lease"):
            self.new_repos()
            self.carry_lanes(8)
            for name in ("pr-7", "pr-8"):
                self.take_lease(name, holder=MY_UUID)
            hook = os.path.join(self.bare, "hooks", "update")
            tm.put_lf(hook, '#!/bin/sh\n[ "$1" != refs/heads/lease/pr-8 ]\n')
            os.chmod(hook, 0o755)
            rc, out, err = self.attempt("computer", "confirm")
            self.assertEqual(rc, 0, "a lane's give back that failed stopped a landed merge's run:\n" + out + err)
            self.assertEqual(len([line for line in (out + err).splitlines() if "pr-8" in line]), 1,
                             "want one line that says the lane's lease was not given back:\n" + out + err)
            self.assertTrue(self.record().released, "the batch's own lease was not given back")
        with self.subTest("a step lease that cannot be written"):
            self.new_repos()
            self.land_queue_merge()
            before = self.put_step("step-fans", MY_UUID, [self.MERGED_FILE])
            hook = os.path.join(self.bare, "hooks", "update")
            tm.put_lf(hook, '#!/bin/sh\n[ "$1" != refs/heads/lease/step-fans ]\n')
            os.chmod(hook, 0o755)
            rc, out, err = self.attempt("computer", "confirm")
            self.assertEqual(rc, 0, "a step lease write that failed stopped a landed merge's run:\n" + out + err)
            self.assertEqual(len([line for line in (out + err).splitlines() if "step-fans" in line]), 1,
                             "want one line that says the step lease was not written:\n" + out + err)
            self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "the after-merge steps did not run")
            self.assertFalse(self.head(), "the branch was not cut")
            self.assertEqual(self.record("step-fans").sha, before, "scope: origin did not refuse the write")
        with self.subTest("step leases that cannot be read"):
            self.new_repos()
            self.land_queue_merge()
            import lease  # an act's record on another host cannot be told live, so the step lease read raises Unknown
            self.assertIsNotNone(lease.put(self.other, "origin", "step-far", "", "\n".join(
                ["lease step-far", "holder: " + MY_UUID, "pid: 1", "host: another-host.invalid"])), "scope: lease/step-far was not planted")
            try:
                rc, out, err = self.attempt("computer", "confirm")
            except lease.Unknown as e:
                self.fail("a step lease read that failed stopped a landed merge's run: %s" % e)
            self.assertEqual(rc, 0, "a step lease read that failed stopped a landed merge's run:\n" + out + err)
            self.assertEqual(len([line for line in (out + err).splitlines() if "step leases could not be read" in line]), 1,
                             "want one line that says the step leases were not read:\n" + out + err)
            self.assertNotIn("Traceback", err)
            self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "the after-merge steps did not run")
            self.assertFalse(self.head(), "the branch was not cut")

    # ---- cost
    def test_the_owner_check_reads_one_lease_with_one_git_start_when_there_is_none(self):
        for held, most in ((False, 1), (True, 4)):
            with self.subTest(held=held):
                self.new_repos()
                if held:
                    self.take_lease(PR_LEASE, holder=MY_UUID)
                names, starts, (rc, out, err) = self.count_named_lease_reads(lambda: self.attempt("computer", "ready"))
                self.assertEqual(rc, 0, out + err)
                self.assertEqual(names, [PR_LEASE], "a computer's ready mark reads the pull request's lease once")
                self.assertTrue(1 <= starts <= most, "the lease read started %d git processes, want at most %d" % (starts, most))

    def after_merge_git_starts(self, run):
        """Run `run()` -> (the git subcommand of each git start that lease.after_merge made, in order, its reads of the merged files
        included, run's result). No start of the merge's other steps counts."""
        import lease
        starts, real_after, real_git, real_merge_git = [], lease.after_merge, lease._git, merge.git

        def verb(args):
            args = list(args)
            while args[0] == "-c":
                args = args[2:]
            return args[0]

        def git(repo, args, *rest, **kwargs):
            starts.append(verb(args))
            return real_git(repo, args, *rest, **kwargs)

        def merge_git(cwd, *args, **kwargs):
            starts.append(verb(args))
            return real_merge_git(cwd, *args, **kwargs)

        def after_merge(*args):
            with unittest.mock.patch.object(lease, "_git", git), unittest.mock.patch.object(merge, "git", merge_git):
                return real_after(*args)
        with unittest.mock.patch.object(lease, "after_merge", after_merge):
            result = run()
        return starts, result

    def test_the_step_lease_update_of_a_landed_merge_starts_only_these_git_processes(self):
        listing = ["ls-remote", "fetch", "log"]  # the step leases, read once for all of them
        merged = ["fetch", "log"]  # the base, then the merged files, once however many leases hold files
        push = ["remote", "for-each-ref", "mktree", "commit-tree", "push", "for-each-ref"]
        for label, leases, want in (
                ("no step lease", (), ["ls-remote"]),
                ("another holder's only", (("step-theirs", OTHER_CLOUD, [self.MERGED_FILE], "feat", True),), listing),
                ("this session's with no files: line", (("step-fans", MY_UUID, None, "feat", False),), listing),
                ("code-taken for the merged branch, given back", (("step-feat", MY_UUID, [self.MERGED_FILE], "feat", True),), listing + push),
                ("a files: line that nothing drops from", (("step-fans", MY_UUID, [self.OPEN_FILE], "feat", False),),
                 listing + merged + ["ls-remote"]),
                ("a files: line that drops a file", (("step-fans", MY_UUID, [self.MERGED_FILE], "feat", False),),
                 listing + merged + ["ls-remote"] + push),
                ("two leases that drop a file", (("step-a", MY_UUID, [self.MERGED_FILE], "feat", False),
                                                 ("step-b", MY_UUID, [self.MERGED_FILE], "feat", False)),
                 listing + merged + (["ls-remote"] + push) * 2)):
            with self.subTest(label):
                self.new_repos()
                for name, holder, files, branch, by_code in leases:
                    if files is None:
                        self.take_lease(name, holder=holder)
                    else:
                        self.put_step(name, holder, files, branch=branch, by_code=by_code)
                starts, (rc, out, err) = self.after_merge_git_starts(lambda: self.attempt("computer", "confirm"))
                self.assertEqual(rc, 0, out + err)
                self.assertEqual(starts, want, "the step lease update started other git processes:\n" + out + err)


if __name__ == "__main__":
    unittest.main()
