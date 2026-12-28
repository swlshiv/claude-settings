#!/usr/bin/env python3
"""The question route the pick check judges.

A question for the owner must reach the page writer in the turn it is asked, because a waiting page is the
only place the owner answers it. Only a repo with no waiting page takes the question box instead. The rule is
the page-writer ruling of the questions decision, stamped 23:31 CST on 1 November.

These cases pin three gaps the check had:

- an ack that carries a later message from the same sender into the turn (the lane-ack debt);
- an owner-facing session, with its own record, whose question goes to @parent, which reaches no one there;
- a question box alone in a repo that has a waiting page, with or without a remote id.

The fixture, the transcript helpers and the run folder come from lint/test_report_guard.py, the one home.
They are borrowed by name here, so this file adds only its cases. Run with:

    python3 lint/test_report_guard_route.py -v
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_report_guard as trg  # noqa: E402  the fixture, helpers and run folder (one home)
import test_report_guard_page_writer as trp  # noqa: E402  the lease repo fixture (one home)
import lease_fixture  # noqa: E402  the lease record fixtures (testing/lease_fixture.py)
import mail as hooks_mail  # noqa: E402  the one reader of a repo's mail addresses (hooks/mail.py)
import mail_fixture  # noqa: E402  the mail calls and output lines (testing/mail_fixture.py)
import guard_search_claim  # noqa: E402  the consult reader (hooks/guard_search_claim.py)

human = trg.human
peer_msg = trg.peer_msg
assistant_text = trg.assistant_text


def setUpModule():
    trg.setUpModule()  # the run folder, CLAUDE_CONFIG_DIR and the model stub, set as test_report_guard sets them


def tearDownModule():
    trg.tearDownModule()


class RouteFixture(trg.SameTurnWriter):
    """test_report_guard's QuestionReachesPageTests fixture, borrowed name by name. A case here reuses it and
    does not copy it, so a change to the shared fixture reaches both files."""

    PAGE = trg.QuestionReachesPageTests.PAGE
    PARENT = trg.QuestionReachesPageTests.PARENT
    LANE_ENV = trg.QuestionReachesPageTests.LANE_ENV
    LANE_ID = trg.QuestionReachesPageTests.LANE_ID
    PICK = trg.QuestionReachesPageTests.PICK
    CHAT_PICK = trg.QuestionReachesPageTests.CHAT_PICK  # the chat form a counted send to the writer requires
    QUESTION = trg.QuestionReachesPageTests.QUESTION
    NO_KEY = trg.QuestionReachesPageTests.NO_KEY  # make_repo's writer default; the same object, so the identity test holds

    setUp = trg.QuestionReachesPageTests.setUp
    make_repo = trg.QuestionReachesPageTests.make_repo
    reply = trg.QuestionReachesPageTests.reply
    box = trg.QuestionReachesPageTests.box
    lane_record = trg.QuestionReachesPageTests.lane_record
    stop = trg.QuestionReachesPageTests.stop
    lane = trg.QuestionReachesPageTests.lane
    lane_repo = trg.QuestionReachesPageTests.lane_repo
    assert_blocked = trg.QuestionReachesPageTests.assert_blocked


class RouteTests(RouteFixture, unittest.TestCase):

    # The ack. The first message from a send's target is the ack of that send and keeps the turn. A later
    # message from the same target is a message of its own and starts a turn.

    def test_rt_red_lane_message_after_the_ack_starts_a_turn(self):
        # Catches: the parent's second message skipped as a second ack, so a question with no send rides on the
        # first send. The ack skip never clears the sender's targets (the lane-ack debt).
        out = self.lane(peer_msg("pick?"), *self.send(session_id="@parent"),
                        peer_msg("got it", from_session=self.PARENT),
                        peer_msg("one more pick?", from_session=self.PARENT),
                        assistant_text(self.reply(self.QUESTION)))
        self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_rt_red_owner_message_after_the_writer_ack_starts_a_turn(self):
        # Catches: the same skip on the page writer's ack. Its second message is skipped as an ack too.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                         peer_msg("got it", from_session=self.WRITER),
                         peer_msg("one more", from_session=self.WRITER),
                         assistant_text(self.reply(self.QUESTION))])
        self.assert_blocked(out, "Pick guard", self.WRITER)

    def test_rt_green_first_ack_then_a_question_keeps_the_turn(self):
        # Catches: the first ack starting a turn of its own, which hides the send the question rides on.
        # Two shapes: the lane's input alone, and a human message before it.
        for label, incoming in (("peers only", [peer_msg("pick?")]),
                                ("human first", [human("decide"), peer_msg("pick?")])):
            with self.subTest(shape=label):
                out = self.lane(*incoming, *self.send(session_id="@parent"),
                                peer_msg("got it", from_session=self.PARENT),
                                assistant_text(self.reply(self.QUESTION)))
                self.assertIsNone(out, "the first ack ended the turn that sent the question")

    def test_rt_green_parent_second_message_with_no_question_passes(self):
        # Catches: the second message starting a turn that then blocks a reply which asks nothing.
        out = self.lane(peer_msg("pick?"), *self.send(session_id="@parent"),
                        peer_msg("got it", from_session=self.PARENT),
                        peer_msg("status?", from_session=self.PARENT),
                        assistant_text("None."))
        self.assertIsNone(out, "a reply that asks nothing was blocked")

    def test_rt_green_question_sent_after_the_second_message_passes(self):
        # Catches: a fix that blocks the send made in the second message's own turn.
        out = self.lane(peer_msg("pick?"), *self.send(session_id="@parent"),
                        peer_msg("got it", from_session=self.PARENT),
                        peer_msg("status?", from_session=self.PARENT),
                        *self.send(session_id="@parent"),
                        assistant_text(self.reply(self.QUESTION)))
        self.assertIsNone(out, "a question sent in its own turn was blocked")

    # The owner-facing session. Its own record, with no lane tag and no parent, makes it owner-facing: a send to
    # @parent reaches no one there, so the question needs the page writer.

    def test_rt_red_owner_record_sends_to_parent_only_blocks(self):
        # Catches: an owner-facing session passing a question because its send went to @parent.
        for label, send in (("@parent", self.send(session_id="@parent")), ("to parent", self.send(to="parent"))):
            with self.subTest(form=label):
                out = self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None), *send,
                                 assistant_text(self.reply(self.PICK))], env_id=self.LANE_ENV)
                self.assertNotIn("Lane pick guard", (out or {}).get("reason", ""), "read as a lane, not an owner")
                self.assert_blocked(out, "Pick guard")

    def test_rt_green_owner_record_sends_to_the_writer_passes(self):
        # Catches: an owner-facing record's send to the writer refused. This is the route the ruling names.
        out = self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None),
                         *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                         assistant_text(self.reply(self.CHAT_PICK))], env_id=self.LANE_ENV)
        self.assertIsNone(out, "the owner's send to the writer was blocked")

    # The question box. In a repo with a waiting page the box is no route: the question goes to the writer.

    def test_rt_red_box_alone_in_a_page_repo_with_a_remote_id_blocks(self):
        # Catches: a box alone passing a question in a repo that has a waiting page.
        out = self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None), *self.box(),
                         assistant_text(self.reply(self.PICK))], env_id=self.LANE_ENV)
        self.assertNotIn("Lane pick guard", (out or {}).get("reason", ""), "read as a lane, not an owner")
        self.assert_blocked(out, "Pick guard")

    def test_rt_red_box_alone_in_a_page_repo_with_no_remote_id_blocks(self):
        # Catches: the no-remote-id path passing a box alone in a repo that has a waiting page.
        out = self.stop([human("decide"), *self.box(), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard")

    def test_rt_green_box_with_a_send_to_the_writer_passes(self):
        # Catches: a box in the turn stopping the writer's send from counting, with or without a remote id.
        writer_turn = [*self.writer_read(self.WRITER), *self.box(), *self.send(session_id=self.WRITER)]
        self.assertIsNone(self.stop([human("decide"), *writer_turn, assistant_text(self.reply(self.CHAT_PICK))]),
                          "the box and the writer send were blocked with no remote id")
        self.assertIsNone(self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None),
                                     *writer_turn, assistant_text(self.reply(self.CHAT_PICK))], env_id=self.LANE_ENV),
                          "the box and the writer send were blocked with a remote id")

    def test_rt_green_box_alone_in_a_repo_with_no_page_passes(self):
        # Catches: a box alone refused in a repo with no waiting page. That repo asks in the reply or the box. The box's pick
        # cites a finished refuter run its turn holds, so the consult rule (decision consult-before-ask) passes it too.
        bare = self.make_repo("bare", page=False)
        cited = trg.QuestionReachesPageTests.CITED
        refuter = trg.refuter_run_records()
        self.assertIsNone(self.stop([human("decide"), *refuter, *self.box(), assistant_text(self.reply(cited))], repo=bare),
                          "the box alone was blocked with no remote id")
        self.assertIsNone(self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None),
                                     *refuter, *self.box(), assistant_text(self.reply(cited))],
                                    env_id=self.LANE_ENV, repo=bare),
                          "the box alone was blocked with a remote id")

    # The lane. Its send to its parent is its route in its own turn.

    def test_rt_green_lane_send_to_parent_in_the_turn_passes(self):
        # Catches: the lane's send to its parent, in its own turn, refused.
        out = self.lane(peer_msg("pick?"), *self.send(session_id="@parent"), assistant_text(self.reply(self.PICK)))
        self.assertIsNone(out, "the lane's send to its parent was blocked")


class MailConsultTests(RouteFixture, unittest.TestCase):
    """A consult sent by mail backs a pick only once a `mail status` result shows it taken (decision session-messages,
    "Receipt"). The repo has no waiting page, so the consult rule alone judges the pick."""

    CONSULTANT = "session_01Consult1"
    git = trp.PickFixture.git
    lease_root = trp.PickFixture.lease_root

    def consult_repo(self):
        root = self.lease_root("consult", lease_fixture.lease_text("consultant", self.CONSULTANT), writer=self.NO_KEY,
                               hat="consultant")
        os.remove(os.path.join(root, ".claude", "layout-extras.json"))
        self.git("remote", "add", "origin", "https://github.com/acme/widgets.git", where=root)
        self.assertEqual(hooks_mail.page_addr(root), "repo/acme-widgets", "scope: the fixture's repo has no role address")
        return root

    def asked(self, root, *acts):
        return self.stop([human("decide"), *acts, assistant_text(self.reply(self.PICK))], repo=root)

    def mailed(self, *status, to=None):
        """A mail of the pick to `to` (the consultant when None), then each `status` output of a `mail status` call."""
        to = to or "cloud/" + self.CONSULTANT
        acts = self.call("Bash", {"command": mail_fixture.send_command(to, "Two ways")},
                         result=mail_fixture.sent_out(to))
        for out in status:
            acts += self.call("Bash", {"command": mail_fixture.status_command()}, result=out)
        return acts

    def assert_backed(self, out, message):
        """No block. A repo with no waiting page still gets its note as a systemMessage."""
        self.assertNotEqual((out or {}).get("decision"), "block", "%s: %s" % (message, out))

    def scoped_repo(self):
        """The consult repo, checked: no consult blocks, and a delivered native send to the consultant passes."""
        root = self.consult_repo()
        self.assert_blocked(self.asked(root), "consult-before-ask")
        self.assert_backed(self.asked(root, *self.send(session_id=self.CONSULTANT, result=self.DELIVERED)),
                           "scope: a delivered send to the consultant did not back the pick")
        return root

    def test_rt_red_a_taken_consult_mail_backs_a_pick(self):
        root = self.scoped_repo()
        out = self.asked(root, *self.mailed(mail_fixture.taken_out("cloud/" + self.CONSULTANT)))
        self.assert_backed(out, "a consult mail shown taken did not back the pick")

    def test_rt_green_an_untaken_consult_mail_does_not_back_a_pick(self):
        root = self.scoped_repo()
        other = "f5e4d3c2b1a0"
        for label, status in (("no status call", ()), ("status open", (mail_fixture.open_out(),)),
                              ("another mail taken", (mail_fixture.taken_out("cloud/" + self.CONSULTANT, other),))):
            with self.subTest(shape=label):
                self.assert_blocked(self.asked(root, *self.mailed(*status)), "consult-before-ask")

    ROLE = "repo/acme-widgets/consultant"

    def test_rt_red_a_taken_mail_to_the_consultant_role_backs_a_pick(self):
        root = self.scoped_repo()
        out = self.asked(root, *self.mailed(mail_fixture.taken_out("cloud/" + self.CONSULTANT), to=self.ROLE))
        self.assert_backed(out, "a consult mail to the consultant role, shown taken, did not back the pick")

    def test_rt_green_a_consultant_role_mail_that_no_consultant_took_does_not_back_a_pick(self):
        root = self.scoped_repo()
        taken = mail_fixture.taken_out("cloud/" + self.CONSULTANT)
        for label, to, status in (("not taken", self.ROLE, (mail_fixture.open_out(),)),
                                  ("another repo's consultant", "repo/acme-other/consultant", (taken,))):
            with self.subTest(shape=label):
                self.assert_blocked(self.asked(root, *self.mailed(*status, to=to)), "consult-before-ask")
        # The Stop check lets a pick mailed to the triage role go as a relayed one, so the consult reader judges it.
        self.assertEqual(self.consulted(root, *self.send(session_id=self.CONSULTANT, result=self.DELIVERED)), [],
                         "scope: a delivered send to the consultant left the consult reader unbacked")
        triage = self.mailed(taken, to="repo/acme-widgets/triage")
        self.assertNotEqual(self.consulted(root, *triage), [], "a taken mail to the triage role counted as a consult")

    def test_rt_red_a_consult_mail_its_sender_took_does_not_back_a_pick(self):
        # Catches: the asking session takes its own mail to the consultant role, and its receipt reads as the consult.
        root = self.scoped_repo()
        run = tempfile.mkdtemp(dir=trg._ISOLATION["dir"])
        self.addCleanup(shutil.rmtree, run, ignore_errors=True)
        for taker, backs in (("consultant", True), ("asker", False)):
            with self.subTest(taken_by=taker):
                status = mail_fixture.status_after_take(os.path.join(run, taker), self.ROLE, "asker", taker)
                out = self.asked(root, *self.mailed(status, to=self.ROLE))
                if backs:
                    self.assert_backed(out, "the consultant's take, as mail status prints it, did not back the pick")
                else:
                    self.assert_blocked(out, "consult-before-ask")

    def consulted(self, root, *acts):
        """The questions the consult reader still leaves unbacked after `acts` (guard_search_claim.consult_gap)."""
        return guard_search_claim.consult_gap([human("decide"), *acts], [("Two ways", [])], root)

    def test_rt_green_a_taken_mail_to_another_address_does_not_back_a_pick(self):
        root = self.scoped_repo()
        to = "cloud/session_01Another1"
        out = self.asked(root, *self.mailed(mail_fixture.taken_out(to), to=to))
        self.assert_blocked(out, "consult-before-ask")


if __name__ == "__main__":
    unittest.main()
