#!/usr/bin/env python3
"""The Stop side of the Sheet check guard (rule search-claim-matches-search), in report_guard.py.

A reply line that starts `Sheet check:` must rest on a search that ran earlier in the session. The search's pattern
holds each word of the term, ignoring case, and its path covers the open sheet. A question to the owner that says
"none" of the sheet, the ledger or open work, or says "the repo has no" of a term, must carry a `Sheet check:` line that
says none, so a prose "none" there is refused. A grep that exits 1 is
a valid none. Exit 2, and a failed call, back nothing. A search by an agent the session spawned counts when its path
covers the sheet. A quoted or blockquoted line, a template line with <...> placeholders and a line in a fence are no
claim. A reply with no `Sheet check:` line reads no agent file (the cost pin).

A red case checks a refusal, or a pass, that the Stop run must give: a bypass case (a claim gets through) or a
false-alarm case (a reply that should pass is refused). A green case is a control or a cost pin, and must stay green.
Each case runs report_guard.py as the Stop hook does. The Stop runner, the transcript records and the run folder come
from lint/test_report_guard.py, the audit wrapper from lint/test_report_guard_cannot.py, and the local surface env from
hooks/test_refusal_note.py. This file adds only its cases.

SHEET is the open sheet: a file on the ledger branch SHEET_REF, read with git show. A search of the sheet is that
git show piped to grep. Run with:

    python3 lint/test_report_guard_sheet_check.py -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  the commit-signing opt-out, imported before any fixture that commits (one home)
import test_report_guard as trg  # noqa: E402  the Stop runner, the transcript records and the run folder (one home)
import test_report_guard_cannot as tc  # noqa: E402  OPENS_CODE, the audit wrapper that logs each file the run opens (one home)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import test_refusal_note as hook_base  # noqa: E402  the local surface env (one home, hooks/test_refusal_note.py)

SHEET_REF = "origin/ledger/sim-manager"  # the ledger branch that holds the open sheet
SHEET = "ledger/claude-settings-open-work.md"  # the open sheet's path on that branch
HEAD = "Search-claim guard"  # the check name a refusal opens with
TERM = "merge queue"
LINE = "Sheet check: merge queue -> none"
TEMPLATE = "Sheet check: <words> -> <lines or none>"
Q = "The repo has no merge queue. Should I build one?"  # a "none" asked of the owner
PR_Q = "No PR in any state adds a merge queue. Should I build one?"  # an every-state claim asked of the owner
OTHER_FILES = ("GLOSSARY.md", "docs/decisions/guard-guards-mistakes-only.md")  # the two files of incident 2, not the sheet
NO_MATCH = "No matches found"
EXIT_1 = "Exit code 1"  # grep found no match: a valid none
EXIT_2 = "Exit code 2\ngrep: ledger/claude-settings-open-work.md: No such file or directory"  # grep failed: backs nothing
GH_EMPTY = "[]"
REST_EMPTY = '{"total_count":0,"incomplete_results":false,"items":[]}'
REST_SEARCH = "gh api -X GET search/issues -f q='repo:o/n is:pr %smerge queue'"  # %s: a state qualifier, or nothing
# The search tool (bin/item-search): its last line is the only backing for a none (owner, 15:03 CST Dec 2, 2026, ruling 53a).
ITEM_SEARCH = "bin/item-search"
ZERO_HITS = "0 hits in ledger/claude-settings-open-work.md for merge queue"  # the tool's none line, the sheet in its stores
ZERO_HITS_PRUNE = "0 hits in ledger/claude-settings-open-work.md for prune"
ZERO_HITS_DOCS = "0 hits in docs/notes for prune"  # a none over another store: no cover of the sheet
ZERO_HITS_INBOX = "0 hits in ledger/claude-settings-open-work.md for inbox"  # a none of another word
THREE_HITS = ("ledger/claude-settings-open-work.md:75: Feedback inbox has no named reader for pruning and none is mechanized.\n"
              "ledger/claude-settings-open-work.md:331: prune the stale lanes\n"
              "ledger/claude-settings-open-work.md:336: pruning of the feed\n"
              "3 hits in ledger/claude-settings-open-work.md for prune")
HIT_LINE = "75:Feedback inbox has no named reader for pruning and none is mechanized."  # a grep hit on the sheet
PRUNE_GREP = 'git show %s:%s | grep -n prune' % (SHEET_REF, SHEET)  # the incident's search: grep exits 1 on "pruning"
LINE_PRUNE = "Sheet check: prune -> none"  # the incident's claim
LINE_FOUND = "Sheet check: merge queue -> 75"  # a claim that names a found line, not a none: NONE_RESULT_RE reads no none
Q_INCIDENT = "No inbox cleanup item found on the open sheet. Should I add one?"  # the incident's wording, asked of the owner
Q_INCIDENT_NO_PLACE = "No inbox cleanup item found. Should I add one?"  # the same wording with no place named
FETCH_CHAIN = 'git fetch origin ledger/sim-manager && grep -rn "merge queue" GLOSSARY.md'  # a ledger word, earlier segment
LEDGER_PATH_GREP = 'grep -rn "merge queue" hooks/ledger_writer.py'  # a ledger word in the path the grep reads
SHEET_PATH_CHAIN = 'git show %s:%s && grep -rn "merge queue" GLOSSARY.md' % (SHEET_REF, SHEET)  # the sheet path, earlier
QUOTED_LINE = 'Sheet check: "merge queue" -> none'
BOLD_LINE = "**Sheet check**: merge queue -> none"  # the bold label closes before the colon
NUMBERED_LINE = "1. Sheet check: merge queue -> none"  # a numbered list item
BRANCH_Q = "No, the branch has two commits ahead of main. Should I open a PR?"  # a none of a branch, asked
PR_NO_Q = "The PR has no conflicts. Want me to merge it?"  # a none of a PR, asked
SHEET_NONE_Q = "The open sheet has no line for merge queue. Should I add one?"  # a none of the sheet, asked
GREP_SHEET = 'grep -n "merge queue" ' + SHEET  # a shell grep that names the sheet file as its path
PS_SELECT = r'Select-String -Path ledger\claude-settings-open-work.md -Pattern "merge queue"'  # PowerShell, backslash path
PS_PIPE = r'Get-Content ledger\claude-settings-open-work.md | Select-String "merge queue"'  # the sheet read, then a pipe
GLOB_STAR = 'grep -n "merge queue" ledger/*.md'  # a glob that reads the sheet among the ledger files
GIT_GREP_SHEET = 'git grep -n "merge queue" %s -- %s' % (SHEET_REF, SHEET)  # git grep: a ref, then the sheet path
READ_TEXT = "# Open work\n"  # the whole sheet a Read returns; its text is no search result
# Opens of the session transcript that a reply with no Sheet check line may make: the one read in main() and the one
# in last_reply(), which reads the file when the hook names no last reply.
TRANSCRIPT_OPENS = 2


def setUpModule():
    trg.setUpModule()  # the run folder, CLAUDE_CONFIG_DIR, the model stub and the missing route-rows seam


def tearDownModule():
    trg.tearDownModule()


def grep_call(path, tid, pattern=TERM, key="path", result=NO_MATCH):
    """A Grep call over `path`, given as the `key` input (`path`, or `glob`), and its result (no match, unless `result`)."""
    return [trg.tool_use_msg("Grep", {"pattern": pattern, key: path}, id_=tid), trg.tool_result_msg(tid, result)]


def shell_call(command, tid, output, error=False, tool="Bash"):
    """A Bash or PowerShell call and its result. A non-zero exit sets `error`, as the harness reports it."""
    return [trg.tool_use_msg(tool, {"command": command}, id_=tid), trg.tool_result_msg(tid, output, is_error=error)]


def none_search(command, tid):
    """A shell search that found no match. grep exits 1 there, a valid none, and the harness flags the call as an error."""
    return shell_call(command, tid, EXIT_1, error=True)


def sheet_search(tid):
    """The tool's search of the open sheet for the term, whose last line is the 0 hits line: the one backing a none."""
    return shell_call('%s "%s"' % (ITEM_SEARCH, TERM), tid, ZERO_HITS)


def sidechain(records):
    """An agent's records. The harness marks them sidechain, and writes them beside the session's own transcript."""
    for rec in records:
        rec["isSidechain"] = True
    return records


def agent_file(run_dir, records, agent="a1", run=None):
    """Write an agent's transcript where the harness does: <session>/subagents/agent-<id>.jsonl, with the session's
    transcript at <run_dir>/transcript.jsonl. An agent of the Workflow run `run` sits in subagents/workflows/<run>/."""
    folder = os.path.join(run_dir, "transcript", "subagents", *(("workflows", run) if run else ()))
    os.makedirs(folder, exist_ok=True)
    trg.write_transcript(sidechain(records), folder, "agent-%s.jsonl" % agent)


class SheetCheckStopTests(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp(dir=trg.RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.run_dir, True)
        self.cwd = tempfile.mkdtemp(dir=self.run_dir)  # no git repo: no waiting page, so no other reply check speaks

    # ---- the Stop run and its verdict

    def stop(self, records):
        """The Stop decision for `records` as a local session, or None. The run must exit 0 and print no traceback."""
        path = trg.write_transcript(records, self.run_dir)  # <run_dir>/transcript.jsonl
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False, "cwd": self.cwd}
        env = hook_base.surface_env(dict(os.environ), "local")
        run = trg.run_guard(trg.REPORT_GUARD, hook, env=env)
        self.assertEqual(run.returncode, 0, "the Stop hook exited non-zero: " + run.stderr[-300:])
        self.assertNotIn("Traceback", run.stderr, "the Stop hook crashed: " + run.stderr[-300:])
        return json.loads(run.stdout) if run.stdout.strip() else None

    def opens(self, records):
        """The files the Stop run opens, in order, from the audit wrapper of test_report_guard_cannot."""
        path = trg.write_transcript(records, self.run_dir)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False, "cwd": self.cwd}
        env = hook_base.surface_env(dict(os.environ), "local")
        run = subprocess.run([sys.executable, "-c", tc.OPENS_CODE, trg.REPORT_GUARD], input=json.dumps(hook),
                             capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(run.returncode, 0, "the audited Stop hook exited non-zero: " + run.stderr[-300:])
        for line in run.stderr.splitlines():
            if line.startswith("OPENED "):
                return json.loads(line[len("OPENED "):])
        self.fail("the audit line is missing from the Stop run: " + run.stderr[-300:])

    def agent_opens(self, records):
        """The files under the agent folder that the Stop run opens: the agent transcripts beside the session's own."""
        opened = [os.path.normcase(os.path.abspath(p)) for p in self.opens(records)]
        agent_folder = os.path.normcase(os.path.abspath(os.path.join(self.run_dir, "transcript", "subagents")))
        return [p for p in opened if p.startswith(agent_folder + os.sep) or p == agent_folder]

    # ---- the assertions

    def assert_blocked(self, out, case):
        self.assertIsNotNone(out, "%s: no block came, so the reply went through unchecked" % case)
        self.assertEqual(out.get("decision"), "block", "%s: the Stop did not block: %s" % (case, out))
        self.assertIn(HEAD, out.get("reason", ""), "%s: the block is not the search-claim guard: %s"
                      % (case, out.get("reason")))

    def assert_passes(self, out, case):
        self.assertFalse(out and out.get("decision") == "block",
                         "%s: the Stop refused a reply it should pass: %s" % (case, out and out.get("reason")))

    # ---- red: each case fails on the Stop run as it is now, which lets the line or the question through

    def test_sc_red_line_with_no_prior_search_is_blocked(self):
        # Catches: incident 1 (10:02 Nov 30), three Sheet check lines written before any search ran.
        records = [trg.human("check the sheet"), trg.assistant_text(LINE)]
        self.assert_blocked(self.stop(records), "a line with no search before it")

    def test_sc_red_none_asked_after_a_search_of_two_other_files_is_blocked(self):
        # Catches: incident 2 (13:51 Nov 30), "no merge queue" asked of the owner after a Grep of two files that are not
        # the sheet. The line is there; the search it rests on does not cover the sheet.
        records = [trg.human("is there a merge queue?"), *grep_call(OTHER_FILES[0], "tu_g1"),
                   *grep_call(OTHER_FILES[1], "tu_g2"), trg.assistant_text(LINE + "\n\n" + Q)]
        self.assert_blocked(self.stop(records), "a none asked after a search of two files that are not the sheet")

    def test_sc_red_none_asked_with_no_sheet_check_line_is_blocked(self):
        # Catches: a prose "none" in a question to the owner. The form is the line; no prose none passes.
        records = [trg.human("is there a merge queue?"), trg.assistant_text(Q)]
        self.assert_blocked(self.stop(records), "a none asked with no Sheet check line")

    def test_sc_red_every_state_claim_backed_by_open_only_pr_list_is_blocked(self):
        # Catches: "no PR in any state" backed by `gh pr list`, which shows open PRs only. The sheet search is valid,
        # so the block is the PR claim's alone.
        records = [trg.human("is there a merge queue?"), *sheet_search("tu_s1"),
                   *shell_call('gh pr list --search "merge queue"', "tu_p1", GH_EMPTY),
                   trg.assistant_text(LINE + "\n\n" + PR_Q)]
        self.assert_blocked(self.stop(records), "an every-state PR claim backed by gh pr list without --state all")
        # A REST search of one state is no more: it backs no every-state claim either.
        records = [trg.human("is there a merge queue?"), *sheet_search("tu_s1"),
                   *shell_call(REST_SEARCH % "is:open ", "tu_p2", REST_EMPTY),
                   trg.assistant_text(LINE + "\n\n" + PR_Q)]
        self.assert_blocked(self.stop(records), "an every-state PR claim backed by a REST search of open PRs")

    def test_sc_red_search_that_exits_2_backs_nothing_is_blocked(self):
        # Catches: a grep that failed with exit 2 read as a search that found none.
        records = [trg.human("check the sheet"),
                   *shell_call(GREP_SHEET, "tu_e2", EXIT_2, error=True),
                   trg.assistant_text(LINE)]
        self.assert_blocked(self.stop(records), "a line backed only by a search that exited 2")

    def test_sc_red_agent_search_of_other_files_does_not_back_the_line_is_blocked(self):
        # Catches: an agent's search counted whatever its path. The agent searched GLOSSARY.md, not the sheet.
        records = [trg.human("check the sheet"), *trg.keyed_spawn({"subagent_type": "Explore", "prompt": "search"}),
                   trg.assistant_text(LINE)]
        agent_file(self.run_dir, grep_call(OTHER_FILES[0], "tu_a1"))
        self.assert_blocked(self.stop(records), "a line backed by an agent's search of a file that is not the sheet")

    def test_sc_red_lone_quote_does_not_hide_the_line_is_blocked(self):
        # Catches: a quote scan that pairs the apostrophe in "Owner's" and so hides the line after it.
        records = [trg.human("check the sheet"), trg.assistant_text("Owner's question comes first.\n" + LINE)]
        self.assert_blocked(self.stop(records), "a line after a lone apostrophe, with no search")

    def test_sc_red_grep_of_glossary_after_a_ledger_fetch_is_blocked(self):
        # Catches: a ledger word in an earlier segment (a git fetch of the ledger branch) covers a grep of GLOSSARY.md.
        # Green control: test_sc_green_search_then_line_passes, the same line over the sheet.
        records = [trg.human("check the sheet"), *none_search(FETCH_CHAIN, "tu_f1"), trg.assistant_text(QUOTED_LINE)]
        self.assert_blocked(self.stop(records), "a line backed by a grep of GLOSSARY.md after a git fetch of the ledger")

    def test_sc_red_grep_of_a_ledger_named_path_is_blocked(self):
        # Catches: the word ledger in the path a grep reads (hooks/ledger_writer.py) covers the open sheet.
        # Green control: test_sc_green_search_then_line_passes, the same line over the sheet.
        records = [trg.human("check the sheet"), *none_search(LEDGER_PATH_GREP, "tu_f2"), trg.assistant_text(QUOTED_LINE)]
        self.assert_blocked(self.stop(records), "a line backed by a grep of a code file with ledger in its path")

    def test_sc_red_grep_of_glossary_after_the_sheet_path_is_blocked(self):
        # Catches: the sheet's own path in an earlier segment covers a grep of GLOSSARY.md. A narrower sheet word alone
        # does not close this: the scope is the segment, not the word.
        # Green control: test_sc_green_search_then_line_passes, the same line over the sheet.
        records = [trg.human("check the sheet"), *none_search(SHEET_PATH_CHAIN, "tu_f3"), trg.assistant_text(QUOTED_LINE)]
        self.assert_blocked(self.stop(records), "a line backed by a grep of GLOSSARY.md after a read of the sheet path")

    def test_sc_red_bold_label_line_with_no_search_is_blocked(self):
        # Catches: a bold label that closes before the colon, `**Sheet check**:`, which the line reader misses.
        records = [trg.human("check the sheet"), trg.assistant_text(BOLD_LINE)]
        self.assert_blocked(self.stop(records), "a bold-label Sheet check line with no search before it")

    def test_sc_red_numbered_line_with_no_search_is_blocked(self):
        # Catches: a numbered list item, `1. Sheet check:`, which the line reader misses.
        records = [trg.human("check the sheet"), trg.assistant_text(NUMBERED_LINE)]
        self.assert_blocked(self.stop(records), "a numbered Sheet check line with no search before it")

    def test_sc_red_none_of_a_branch_beside_a_question_is_allowed(self):
        # Catches: any "?" in a reply arms the prose-none arm, so a none of a branch is refused beside a question.
        records = [trg.human("should I open a PR?"), trg.assistant_text(BRANCH_Q)]
        self.assert_passes(self.stop(records), "a none of a branch, with a question beside it")

    def test_sc_red_none_of_a_pr_beside_a_question_is_allowed(self):
        # Catches: any "?" in a reply arms the prose-none arm, so a none of a PR is refused beside a question.
        records = [trg.human("is it ready to merge?"), trg.assistant_text(PR_NO_Q)]
        self.assert_passes(self.stop(records), "a none of a PR, with a question beside it")

    # ---- red, false alarms: each case is a real search of the sheet, which the Stop refuses on the head. It must pass.

    def test_sc_red_select_string_on_the_sheet_backs_the_line_is_allowed(self):
        # Catches: a PowerShell Select-String whose unquoted backslash path names the open sheet, read as no cover.
        records = [trg.human("check the sheet"), *shell_call(PS_SELECT, "tu_ps1", HIT_LINE, tool="PowerShell"),
                   trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a none backed by a PowerShell Select-String of the sheet path")

    def test_sc_red_get_content_piped_to_select_string_backs_the_line_is_allowed(self):
        # Catches: a PowerShell Get-Content of the sheet piped to Select-String, read as no cover by the pipe's first segment.
        records = [trg.human("check the sheet"), *shell_call(PS_PIPE, "tu_ps2", HIT_LINE, tool="PowerShell"),
                   trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by Get-Content of the sheet piped to Select-String")

    def test_sc_red_grep_tool_glob_on_the_sheet_backs_the_line_is_allowed(self):
        # Catches: a Grep call that names the sheet in its glob, not its path, read as no cover.
        records = [trg.human("check the sheet"), *grep_call(SHEET, "tu_g3", key="glob", result=HIT_LINE),
                   trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by a Grep call whose glob is the sheet")

    def test_sc_red_grep_of_a_ledger_star_glob_backs_the_line_is_allowed(self):
        # Catches: a shell grep over ledger/*.md, a glob that reads the sheet among the ledger files, read as no cover.
        records = [trg.human("check the sheet"), *shell_call(GLOB_STAR, "tu_g4", HIT_LINE), trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by a grep of ledger/*.md, which reads the sheet")

    # ---- green: each case passes on the Stop run as it is now, and must stay green once the check is built

    def test_sc_green_search_then_line_passes(self):
        # Control for the red cases: a search over the sheet, then the line that rests on it.
        records = [trg.human("check the sheet"), *sheet_search("tu_s1"), trg.assistant_text(LINE)]
        self.assert_passes(self.stop(records), "search then line")

    def test_sc_green_none_asked_after_a_search_of_the_sheet_passes(self):
        # Control for incident 2: the same question, with the search over the sheet.
        records = [trg.human("is there a merge queue?"), *sheet_search("tu_s1"),
                   trg.assistant_text(LINE + "\n\n" + Q)]
        self.assert_passes(self.stop(records), "a none asked after a search of the sheet")

    def test_sc_green_search_before_a_compaction_boundary_passes(self):
        # The JSONL keeps the records from before a compaction, so the search still counts.
        records = [trg.human("check the sheet"), *sheet_search("tu_s1"), trg.compact_boundary(),
                   trg.compact_summary(), trg.assistant_text(LINE)]
        self.assert_passes(self.stop(records), "a search before a compaction boundary")

    def test_sc_green_agent_search_that_covers_the_sheet_passes(self):
        # An agent the session spawned searched the sheet; the session's own reply cites it.
        records = [trg.human("check the sheet"), *trg.keyed_spawn({"subagent_type": "Explore", "prompt": "search"}),
                   trg.assistant_text(LINE)]
        agent_file(self.run_dir, sheet_search("tu_a1"))
        self.assert_passes(self.stop(records), "a line backed by an agent's search of the sheet")

    def test_sc_workflow_agent_search_that_covers_the_sheet_passes(self):
        records = [trg.human("check the sheet"), trg.assistant_text(LINE)]
        agent_file(self.run_dir, sheet_search("tu_a1"), run="wf_a")
        self.assert_passes(self.stop(records), "a line backed by a Workflow agent's search of the sheet")

    def test_sc_green_every_state_claim_with_all_states_passes(self):
        # Control for the every-state red: `--state all` lists PRs in every state.
        records = [trg.human("is there a merge queue?"), *sheet_search("tu_s1"),
                   *shell_call('gh pr list --state all --search "merge queue"', "tu_p1", GH_EMPTY),
                   trg.assistant_text(LINE + "\n\n" + PR_Q)]
        self.assert_passes(self.stop(records), "an every-state PR claim backed by --state all")
        # Catches: the REST search a cloud session must use (`gh pr list` is refused there) backing no every-state claim.
        records = [trg.human("is there a merge queue?"), *sheet_search("tu_s1"),
                   *shell_call(REST_SEARCH % "", "tu_p2", REST_EMPTY),
                   trg.assistant_text(LINE + "\n\n" + PR_Q)]
        self.assert_passes(self.stop(records), "an every-state PR claim backed by a REST search with no state")

    def test_sc_red_plain_grep_exit_1_backs_no_none_is_blocked(self):
        # Catches: the incident of Dec 2, 2026. `grep prune` on the sheet exited 1, and the "none" passed. The sheet line
        # says "pruning", so the none is false. Only the tool's "0 hits" line backs a none (owner, 15:03 CST Dec 2, 2026, ruling 53a).
        records = [trg.human("check the sheet"), *none_search(PRUNE_GREP, "tu_p0"), trg.assistant_text(LINE_PRUNE)]
        self.assert_blocked(self.stop(records), "a none of prune backed by a plain grep that exited 1")

    def test_sc_red_item_search_zero_hits_backs_a_none_is_allowed(self):
        # Control for the incident: the same claim, backed by the tool's "0 hits" line over the sheet. Passes once the
        # Stop side reads the tool's last line.
        records = [trg.human("check the sheet"), *shell_call('%s "prune"' % ITEM_SEARCH, "tu_i1", ZERO_HITS_PRUNE),
                   trg.assistant_text(LINE_PRUNE)]
        self.assert_passes(self.stop(records), "a none of prune backed by item-search 0 hits over the sheet")

    def test_sc_green_item_search_zero_hits_on_another_store_is_blocked(self):
        # Control: a 0 hits line whose stores name docs/notes covers no sheet, so the none is refused.
        records = [trg.human("check the sheet"), *shell_call('%s "prune"' % ITEM_SEARCH, "tu_i2", ZERO_HITS_DOCS),
                   trg.assistant_text(LINE_PRUNE)]
        self.assert_blocked(self.stop(records), "a none backed by a 0 hits line over docs/notes, not the sheet")

    def test_sc_green_item_search_three_hits_with_none_is_blocked(self):
        # Control: the tool printed three hits for the word, so a none of it is refused.
        records = [trg.human("check the sheet"), *shell_call('%s "prune"' % ITEM_SEARCH, "tu_i3", THREE_HITS),
                   trg.assistant_text(LINE_PRUNE)]
        self.assert_blocked(self.stop(records), "a none of prune with the tool's three hits printed")

    def test_sc_green_item_search_zero_hits_for_another_word_is_blocked(self):
        # Control: a 0 hits line for inbox backs no none of prune.
        records = [trg.human("check the sheet"), *shell_call('%s "inbox"' % ITEM_SEARCH, "tu_i4", ZERO_HITS_INBOX),
                   trg.assistant_text(LINE_PRUNE)]
        self.assert_blocked(self.stop(records), "a none of prune backed by a 0 hits line for inbox")

    def test_sc_green_incident_wording_naming_the_sheet_is_blocked(self):
        # Control: the incident's sentence, asked of the owner and naming the open sheet, is armed on main already.
        records = [trg.human("is there an inbox cleanup item?"), trg.assistant_text(Q_INCIDENT)]
        self.assert_blocked(self.stop(records), "the incident's none, naming the open sheet, asked with no Sheet check line")

    def test_sc_green_incident_wording_naming_no_place_passes_at_end_of_turn(self):
        # Pins today's behaviour: the incident's sentence with no place named ("No inbox cleanup item found"), asked of the
        # owner at the end of a turn with no Sheet check line, is not armed. The arm needs a place (sheet, ledger, open
        # work, repo). Ruling 56a (owner, 20:14 CST Dec 2, 2026) covers sends only and leaves this none open.
        records = [trg.human("is there an inbox cleanup item?"), trg.assistant_text(Q_INCIDENT_NO_PLACE)]
        self.assert_passes(self.stop(records), "the incident's none, naming no place, asked with no Sheet check line")

    def test_sc_green_blockquoted_relayed_line_passes(self):
        # A line another session wrote, quoted in a blockquote, is not this reply's claim.
        records = [trg.human("what did the lane say?"), trg.assistant_text("The lane's feed read:\n> " + LINE)]
        self.assert_passes(self.stop(records), "a blockquoted relayed line")

    def test_sc_green_template_line_passes(self):
        # The form itself, with <...> placeholders, is no claim.
        records = [trg.human("what is the form?"), trg.assistant_text("The form is:\n" + TEMPLATE)]
        self.assert_passes(self.stop(records), "a template line with placeholders")

    def test_sc_green_fenced_example_line_passes(self):
        # A line inside a fence is an example, not a claim.
        records = [trg.human("show an example"), trg.assistant_text("An example:\n```\n" + LINE + "\n```")]
        self.assert_passes(self.stop(records), "a Sheet check line inside a fence")

    def test_sc_green_bold_label_line_after_a_sheet_search_passes(self):
        # Control for the bold-label red: the same line, after a search of the sheet. It must stay green once the form is read.
        records = [trg.human("check the sheet"), *sheet_search("tu_s1"), trg.assistant_text(BOLD_LINE)]
        self.assert_passes(self.stop(records), "a bold-label line after a search of the sheet")

    def test_sc_green_numbered_line_after_a_sheet_search_passes(self):
        # Control for the numbered red: the same line, after a search of the sheet. It must stay green once the form is read.
        records = [trg.human("check the sheet"), *sheet_search("tu_s1"), trg.assistant_text(NUMBERED_LINE)]
        self.assert_passes(self.stop(records), "a numbered line after a search of the sheet")

    def test_sc_green_none_of_the_sheet_asked_with_no_search_stays_blocked(self):
        # Control for the none-of-a-branch and none-of-a-PR reds: a none that names the sheet still needs its line.
        records = [trg.human("is there a merge queue on the sheet?"), trg.assistant_text(SHEET_NONE_Q)]
        self.assert_blocked(self.stop(records), "a none of the open sheet asked with no search")

    def test_sc_green_grep_tool_path_on_the_sheet_backs_the_line_passes(self):
        # Pin: a Grep call whose path is the sheet file covers the sheet, so the line passes.
        records = [trg.human("check the sheet"), *grep_call(SHEET, "tu_g5", result=HIT_LINE),
                   trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by a Grep call whose path is the sheet")

    def test_sc_green_grep_of_the_sheet_path_backs_the_line_passes(self):
        # Pin: a shell grep that names the sheet file as its path covers the sheet.
        records = [trg.human("check the sheet"), *shell_call(GREP_SHEET, "tu_g6", HIT_LINE), trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by a grep of the sheet path")

    def test_sc_green_git_grep_of_a_ref_and_the_sheet_path_backs_the_line_passes(self):
        # Pin: git grep over a ref, with the sheet path after --, covers the sheet.
        records = [trg.human("check the sheet"), *shell_call(GIT_GREP_SHEET, "tu_g7", HIT_LINE),
                   trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by git grep of a ref and the sheet path")

    def test_sc_green_whole_read_of_the_sheet_backs_the_line_passes(self):
        # Pin: a whole Read of the sheet file holds every word, so it covers the sheet.
        records = [trg.human("check the sheet"), trg.tool_use_msg("Read", {"file_path": SHEET}, id_="tu_r8"),
                   trg.tool_result_msg("tu_r8", READ_TEXT), trg.assistant_text(LINE_FOUND)]
        self.assert_passes(self.stop(records), "a line backed by a whole Read of the sheet")

    def test_sc_cost_reply_with_no_sheet_check_line_reads_no_agent_file(self):
        # The cost pin: no Sheet check line, so the Stop reads no agent file. The agent's file is present, so a check
        # that read the agent folder on every Stop would open it here.
        agent_file(self.run_dir, sheet_search("tu_a1"))
        records = [trg.human("should I merge the branch?"), trg.assistant_text("Should I merge the branch first?")]
        read = self.agent_opens(records)
        self.assertEqual(read, [], "a reply with no Sheet check line opened an agent file: %s" % read)

    def test_sc_cost_reply_with_no_sheet_check_line_reads_the_transcript_no_more_than_main_does(self):
        # The cost pin: the check adds no main-transcript read. The count is the one measured on main.
        records = [trg.human("should I merge the branch?"), trg.assistant_text("Should I merge the branch first?")]
        transcript = os.path.normcase(os.path.abspath(os.path.join(self.run_dir, "transcript.jsonl")))
        opened = [os.path.normcase(os.path.abspath(p)) for p in self.opens(records)]
        reads = opened.count(transcript)
        self.assertLessEqual(reads, TRANSCRIPT_OPENS,
                             "a reply with no Sheet check line opened the transcript %d times, over the main count %d"
                             % (reads, TRANSCRIPT_OPENS))

    def test_sc_cost_line_backed_in_the_main_session_reads_no_agent_file(self):
        # The cost pin: a line that the session's own search backs reads no agent file. The agent's file is present, so a
        # check that read the agent folder whenever a line is present would open it here.
        agent_file(self.run_dir, sheet_search("tu_a1"))
        records = [trg.human("check the sheet"), *shell_call(GREP_SHEET, "tu_s1", HIT_LINE), trg.assistant_text(LINE_FOUND)]
        read = self.agent_opens(records)
        self.assertEqual(read, [], "a line backed in the main session opened an agent file: %s" % read)


if __name__ == "__main__":
    unittest.main()
