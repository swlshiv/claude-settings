#!/usr/bin/env python3
"""Cases for the Stop check that makes the page writer print the waiting page's link in its last reply of
the turn (roadmap step surface-page-link-in-chat; skill waiting-page, section "Print the page link").
Standard library only, and no test runner.

Run it from the repository root:

    python3 hooks/test_page_link_check.py

CASE_ONLY=<text> runs only the cases whose name holds the text, so one case runs by name:

    env CASE_ONLY=case_m04 python3 hooks/test_page_link_check.py

The fixtures and the Stop runner are those of hooks/test_waiting_export.py, imported here, not copied. Each
case runs hooks/feedback_guard.py as the Stop hook does, with the transcript it names. The copy commit comes
after the 19:00 write, so the export check passes in every case and only the link check can block.

Each block case is P01 with one change, and each pass case is G01 with one change, so each result is caused
by that change. P01 is the canonical red: a stub that always passes fails it.
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_waiting_export as twe  # noqa: E402  the shared fixtures and run_stop (one home)
from shared_names import MACHINE_TAGS, TASK_NOTIFICATION_TAG  # noqa: E402  the machine notice tags, one home
import layout  # noqa: E402  the registry and the waiting page id (lint/layout.py)
import report_guard as RG  # noqa: E402  the one home of the correction tail, CORRECTION_TAIL (lint/report_guard.py)
import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)
import store_proof_test  # noqa: E402  the one fixture of a store_write.py run (hooks/store_proof_test.py)

LINK = "https://claude.ai/artifact/"  # the link form the reason names
CODE_URL = "https://claude.ai/code/artifact/" + twe.PAGE_ID  # the same artifact, the other URL form
WAIT2_URL = "https://claude.ai/artifact/" + twe.PAGE_ID + "2"  # an id that only starts with the page id
UNLISTED_URL = "https://claude.ai/artifact/unlisted9"  # an artifact the page does not hold, so a write to it is no page write
MISSING = os.path.join(twe.ROOT, "missing", "transcript.jsonl")  # a transcript path with no file
FROZEN_NAMES = ("feedback_guard", "settings.json")  # the frozen hook and settings files (hooks/guard_frozen.py)


# --------------------------------------------------------------------------- fixtures

def page_of(root):
    """The repo's waiting page URL, read through layout."""
    return layout.waiting_page(root)  # glossary-ok: layout's function name, a code name the glossary keeps


def page_repo(name, extras=None):
    """A repo whose copy has a commit at 17:00 and one at 20:00, so the 19:00 write is covered by the export."""
    root = twe.roadmap_repo(name, [(twe.at(17), twe.item(twe.FOLDER, 1)), (twe.at(20), twe.item(twe.FOLDER, 2))],
                            extras=extras)
    twe.check("%s scope: the newest copy commit is after the 19:00 write" % name.upper(),
              twe.newest_copy(root, twe.FOLDER) == twe.at(20), twe.newest_copy(root, twe.FOLDER))
    return root


def queue_repo(name):
    """A repo whose waiting page is QUEUE_ID, so a link to PAGE_URL names another artifact."""
    root = page_repo(name, extras=twe.registry(page_id=twe.QUEUE_ID, page_url=twe.QUEUE_URL))
    twe.check("%s scope: the waiting page id is %s" % (name.upper(), twe.QUEUE_ID),
              layout.artifact_id(page_of(root)) == twe.QUEUE_ID, page_of(root))
    return root


def no_page_repo(name):
    """A repo with a reference artifact and no waiting page."""
    data = json.loads(twe.registry())
    data["artifacts"] = [a for a in data["artifacts"] if a["role"] != "waiting-page"]
    root = twe.make_repo(name, json.dumps(data))
    twe.check("%s scope: the repo names no waiting page" % name.upper(), page_of(root) == "unknown",
              page_of(root))
    return root


def page_turn(reply, when=19, **write):
    """One turn: the owner's message, a page write at `when`:00, and one reply text. `write` goes to page_write."""
    return [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(when), **write) + [twe.say(twe.at(when, 2), reply)]


def store_turn(reply, command=store_proof_test.COMMAND, lines=None, is_error=False):
    """One turn: the owner's message, a shell call at 21:00 (after the copy's newest commit, so no export is owed) that
    prints `lines`, a store write of item q98 by default, and one reply text. It holds no ArtifactData call."""
    return ([twe.owner(twe.at(20, 50))] + store_run(twe.at(21), twe.at(21, 1), command, lines, is_error)
            + [twe.say(twe.at(21, 2), reply)])


def store_run(called, answered, command=store_proof_test.COMMAND, lines=None, is_error=False):
    """The shell call of store_write.py at `called` and its result at `answered`, which prints `lines`."""
    content = store_proof_test.output(*([store_proof_test.line()] if lines is None else lines))
    return [twe.call(called, "s1", "Bash", {"command": command}), twe.result(answered, "s1", content, is_error)]


# --------------------------------------------------------------------------- expectations

def expect_link_block(name, p, named=LINK):
    """A block whose reason names `named` (the link form by default), and names no frozen hook or settings file."""
    obj = twe.expect_block(name, p, (named,))
    reason = obj.get("reason") or ""
    twe.check(name + ": the reason names no frozen hook or settings file",
              not any(word in reason for word in FROZEN_NAMES), reason)
    return obj


# --------------------------------------------------------------------------- block cases (red on the old code)

def case_p01_writes_page_reply_lacks_id_blocks():
    """The canonical red: the writer posts an item and its last reply names no link."""
    expect_link_block("P01", twe.run_stop("p01", page_repo("p01"), page_turn("Done.")))


def case_p02_update_of_the_page_blocks():
    """P01 with one change: the write is an update."""
    expect_link_block("P02", twe.run_stop("p02", page_repo("p02"), page_turn("Done.", action="update")))


def case_p03_batch_write_blocks():
    """P01 with one change: the write is a batch that names an exported collection."""
    expect_link_block("P03", twe.run_stop("p03", page_repo("p03"), page_turn("Done.", action="batch")))


def case_p04_delete_of_an_exported_collection_blocks():
    """P01 with one change: the write deletes an answer, and answers is exported."""
    records = [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19), action="delete", collection=None,
                                                          doc_id="answers/a1") + [twe.say(twe.at(19, 2), "Done.")]
    expect_link_block("P04", twe.run_stop("p04", page_repo("p04"), records))


def case_p05_link_only_in_an_earlier_text_blocks():
    """P01 with one change: the link is in an earlier text of the turn, and the last text names none."""
    records = [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19)) + [
        twe.say(twe.at(19, 2), "Link: " + twe.PAGE_URL),
        twe.call(twe.at(19, 3), "b2", "Bash", {"command": "ls"}), twe.result(twe.at(19, 4), "b2", "README.md\n"),
        twe.say(twe.at(19, 5), "Done.")]
    expect_link_block("P05", twe.run_stop("p05", page_repo("p05"), records))


def case_p06_link_only_in_the_previous_turn_blocks():
    """P01 with one change: the link is in the reply of an earlier turn, and this turn's reply names none."""
    records = [twe.owner(twe.at(18, 40), "first turn"), twe.say(twe.at(18, 41), "Link: " + twe.PAGE_URL),
               twe.owner(twe.at(18, 50), "second turn")] + twe.page_write(twe.at(19)) + [
        twe.say(twe.at(19, 2), "Done.")]
    expect_link_block("P06", twe.run_stop("p06", page_repo("p06"), records))


def case_p07_machine_notice_does_not_start_a_turn_blocks():
    """P01 with one change: a system notice comes after the write. It is no real user message, so the write
    stays in the turn and the last reply still has to name the link."""
    records = page_turn("Done.") + [twe.rec(twe.at(19, 3), "user", MACHINE_TAGS[0] + "\nA notice.\n"),
                                    twe.say(twe.at(19, 4), "All set.")]
    expect_link_block("P07", twe.run_stop("p07", page_repo("p07"), records))


def case_p08_reply_links_another_artifact_blocks():
    """P01 with one change: the reply links the reference artifact, not the waiting page."""
    expect_link_block("P08", twe.run_stop("p08", page_repo("p08"), page_turn("Link: " + twe.REF_URL)))


def case_p09_reply_links_an_id_that_only_starts_with_the_page_id_blocks():
    """P01 with one change: the reply links an id that begins with the page id. The id compares whole."""
    expect_link_block("P09", twe.run_stop("p09", page_repo("p09"), page_turn("Link: " + WAIT2_URL)))


def case_p10_queue_page_reply_with_the_old_id_blocks():
    """The waiting page is QUEUE_ID, and the reply links the old page id. The id is read from layout, not fixed."""
    root = queue_repo("p10")
    expect_link_block("P10", twe.run_stop("p10", root, page_turn("Link: " + twe.PAGE_URL, url=twe.QUEUE_URL)))


def case_p11_full_size_turn_with_no_link_blocks():
    """P01 at full size: a turn of many texts, none of which names the link."""
    records = [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19)) + [
        twe.say(twe.at(19, 2), "filler %d" % k) for k in range(twe.FULL_SIZE)]
    twe.check("P11 scope: the turn holds %d or more records" % twe.FULL_SIZE, len(records) > twe.FULL_SIZE,
              len(records))
    expect_link_block("P11", twe.run_stop("p11", page_repo("p11"), records))


def case_p12_link_refusal_ends_with_the_correction_tail():
    """P01 read for its ending: the refusal ends with report_guard.CORRECTION_TAIL, the one shared line that every
    reply refusal but a missing report ends with."""
    obj = expect_link_block("P12", twe.run_stop("p12", page_repo("p12"), page_turn("Done.")))
    reason = obj.get("reason") or ""
    tail = getattr(RG, "CORRECTION_TAIL", "")
    twe.check("P12: the link refusal ends with report_guard.CORRECTION_TAIL", bool(tail) and reason.endswith(tail),
              "tail=%r reason=%r" % (tail, reason))


HOSTED = "https://waiting.made-up.workers.dev"  # a made-up hosted origin
HOSTED_URL = HOSTED + "/?addr=repo/acme-widgets"


# values of "hosted-origin" that are not https://<host>
BAD_ORIGINS = (("slash", HOSTED + "/"), ("upper", "https://Waiting.made-up.workers.dev"), ("port", HOSTED + ":8443"))


def hosted_repo(name, hosted=True, origin=HOSTED):
    """page_repo with a GitHub origin, and the waiting entry's "hosted-origin" key, `origin`, unless `hosted` is False."""
    data = json.loads(twe.registry())
    if hosted:
        next(a for a in data["artifacts"] if a["role"] == layout.WAITING_ROLE)["hosted-origin"] = origin
    root = page_repo(name, extras=json.dumps(data))
    twe.git(root, "remote", "add", "origin", "https://github.com/acme/widgets.git")
    return root


# Mixed turns: two writes whose valid links differ. Each write must be answered by a link that is valid for that
# write: a claude.ai write by its own claude.ai link, a hosted write by the hosted address, a store write by the
# registered link or the hosted address.

def mixed_turn(reply, first, second, after=()):
    """One turn: the owner's message, the records `first` then `second`, one reply text, then `after`."""
    return [twe.owner(twe.at(18, 50))] + first + second + [twe.say(twe.at(21, 5), reply)] + list(after)


def claude_then_store(reply, after=()):
    return mixed_turn(reply, twe.page_write(twe.at(19)), store_run(twe.at(21), twe.at(21, 1)), after)


def store_then_claude(reply):
    return mixed_turn(reply, store_run(twe.at(18, 55), twe.at(18, 56)), twe.page_write(twe.at(19)))


def claude_then_hosted(reply):
    return mixed_turn(reply, twe.page_write(twe.at(19)),
                      twe.page_write(twe.at(20), tid="w2", url=HOSTED_URL, doc_id="fb-2"))


def hosted_then_claude(reply):
    return mixed_turn(reply, twe.page_write(twe.at(19), url=HOSTED_URL),
                      twe.page_write(twe.at(20), tid="w2", doc_id="fb-2"))


def later_wake():
    """A notice after the reply, and a reply to it that names no link."""
    return [twe.rec(twe.at(21, 6), "user", TASK_NOTIFICATION_TAG + "\nLane done.\n"),
            twe.say(twe.at(21, 7), "Lane merged.")]


BOTH_LINKS = "Pages: %s and %s" % (twe.PAGE_URL, HOSTED_URL)


def mixed_stop(label, records):
    return twe.run_stop(label, hosted_repo(label), records)


def case_h01_write_to_the_hosted_address_is_a_page_write():
    """The match is layout's: a write at the hosted address owes a link, and the hosted link in the reply pays it.
    Controls: with no "hosted-origin" key, or another repo's addr, the write is no page write. The hosted link does not
    pay a write to the claude.ai link. In a turn with both kinds of write, each needs its own link, in either order.
    A "hosted-origin" that is not https://<host> acts as no key: a claude.ai write still blocks, its link still pays
    it, and a write at the hosted address is no page write."""
    expect_link_block("H01", twe.run_stop("h01", hosted_repo("h01"), page_turn("Done.", url=HOSTED_URL)), named=HOSTED)
    twe.expect_pass("H01 linked", twe.run_stop("h01l", hosted_repo("h01l"),
                                               page_turn("Page: " + HOSTED_URL, url=HOSTED_URL)))
    other = HOSTED + "/?addr=repo/acme-gadgets"
    twe.expect_pass("H01 other addr", twe.run_stop("h01a", hosted_repo("h01a"), page_turn("Done.", url=other)))
    twe.expect_pass("H01 no origin key", twe.run_stop("h01n", hosted_repo("h01n", hosted=False),
                                                      page_turn("Done.", url=HOSTED_URL)))
    expect_link_block("H01 hosted link for a claude.ai write",
                      twe.run_stop("h01c", hosted_repo("h01c"), page_turn("Page: " + HOSTED_URL)), LINK + twe.PAGE_ID)
    expect_link_block("H01 claude.ai then hosted, hosted reply",
                      mixed_stop("h01-ch", claude_then_hosted("Page: " + HOSTED_URL)), LINK + twe.PAGE_ID)
    expect_link_block("H01 hosted then claude.ai, claude.ai reply",
                      mixed_stop("h01-hc", hosted_then_claude("Page: " + twe.PAGE_URL)), HOSTED_URL)
    twe.expect_pass("H01 claude.ai then hosted, both links", mixed_stop("h01-chb", claude_then_hosted(BOTH_LINKS)))
    twe.expect_pass("H01 hosted then claude.ai, both links", mixed_stop("h01-hcb", hosted_then_claude(BOTH_LINKS)))
    for label, bad in BAD_ORIGINS:
        root = hosted_repo("h01-bad-" + label, origin=bad)
        expect_link_block("H01 malformed origin (%s): a claude.ai write blocks as with no key" % label,
                          twe.run_stop("h01-b-" + label, root, page_turn("Done.")), LINK + twe.PAGE_ID)
        twe.expect_pass("H01 malformed origin (%s): the claude.ai link pays" % label,
                        twe.run_stop("h01-bl-" + label, root, page_turn("Page: " + twe.PAGE_URL)))
        twe.expect_pass("H01 malformed origin (%s): a hosted write is no page write" % label,
                        twe.run_stop("h01-bh-" + label, root, page_turn("Done.", url=HOSTED_URL)))


def case_p13_store_write_reply_lacks_link_blocks():
    """A run of store_write.py that printed a written doc is a page write, so the reply owes the registered link. No
    meta/page read names the writer: the script itself refuses a session without lease/triage. The hosted address of
    this repo pays it too, and another repo's does not. It does not pay a claude.ai write of the same turn, in either
    order, also through a reply that a later notice seals."""
    root = page_repo("p13")

    def stop(label, reply="Done.", **turn):
        return twe.run_stop(label, root, store_turn(reply, **turn), writer=None)

    for label, lines in (("p13", None), ("p13-delete", [store_proof_test.line(op="delete")]),
                         ("p13-receipt", [store_proof_test.line("receipts/q98", None)])):
        expect_link_block(label, stop(label, lines=lines), LINK + twe.PAGE_ID)
    twe.expect_pass("p13 control: the reply names the link", stop("p13-linked", reply="Page: " + twe.PAGE_URL))
    for number, (label, command) in enumerate(store_proof_test.NOT_RUNS):
        twe.expect_pass("p13 control: %s" % label, stop("p13-not-run-%d" % number, command=command))
    twe.expect_pass("p13 control: an errored run", stop("p13-errored", is_error=True))
    twe.expect_pass("p13 control: a meta write alone",
                    stop("p13-meta", lines=[store_proof_test.line("meta/page", None, "update")]))
    hosted = hosted_repo("p13h")
    twe.expect_pass("p13 control: the reply names the hosted address",
                    twe.run_stop("p13-hosted", hosted, store_turn("Page: " + HOSTED_URL), writer=None))
    other = "Page: " + HOSTED + "/?addr=repo/acme-gadgets"
    expect_link_block("p13 another repo's addr",
                      twe.run_stop("p13-other", hosted, store_turn(other), writer=None), LINK + twe.PAGE_ID)
    for label, records in (("claude.ai then store", claude_then_store("Page: " + HOSTED_URL)),
                           ("store then claude.ai", store_then_claude("Page: " + HOSTED_URL)),
                           ("sealed", claude_then_store("Page: " + HOSTED_URL, after=later_wake()))):
        expect_link_block("p13 %s, hosted reply" % label,
                          mixed_stop("p13-" + label.replace(" ", "-"), records), LINK + twe.PAGE_ID)
    for label, records in (("p13-cs-both", claude_then_store(BOTH_LINKS)), ("p13-sc-both", store_then_claude(BOTH_LINKS)),
                           ("p13-wake-both", claude_then_store(BOTH_LINKS, after=later_wake()))):
        twe.expect_pass(label, mixed_stop(label, records))


def marked_repo(name, mark):
    """A swlshiv repo whose origin/roadmap holds the page mark `mark`, and whose waiting entry has no "hosted-origin"."""
    root = twe.roadmap_repo(name, [(twe.at(17), twe.item(twe.FOLDER, 1)),
                                   (twe.at(20), dict(twe.item(twe.FOLDER, 2), **{twe.FOLDER + "/meta/page.json": mark}))])
    twe.git(root, "remote", "add", "origin", "https://github.com/swlshiv/widgets.git")
    return root


def case_h02_a_marked_repos_hosted_link_pays_and_no_other():
    """A store write in a repo marked `hosted: true`: the reply's hosted address, at lint/layout.json's "hosted-origin",
    answers it. Another repo's addr or another origin does not. A repo marked false refuses the same hosted link."""
    origin = layout.layout().get("hosted-origin")
    twe.check("H02: lint/layout.json names the hosted origin", bool(origin), repr(origin))
    origin = origin or HOSTED
    own = "Page: %s/?addr=repo/swlshiv-widgets" % origin

    def stop(label, reply, mark='{"hosted": true}'):
        return twe.run_stop(label, marked_repo(label, mark), store_turn(reply), writer=None)

    twe.expect_pass("H02 the marked repo's hosted link pays", stop("h02", own))
    for label, reply in (("another repo's addr", "Page: %s/?addr=repo/swlshiv-gadgets" % origin),
                         ("another origin", "Page: https://other.made-up.workers.dev/?addr=repo/swlshiv-widgets")):
        twe.expect_block("H02 %s" % label, stop("h02-" + label.split()[1], reply), ())
    expect_link_block("H02 unmarked repo, hosted link", stop("h02-off", own, mark='{"hosted": false}'),
                      LINK + twe.PAGE_ID)


# --------------------------------------------------------------------------- pass cases (green on the old code)

def case_g01_reply_with_the_link_passes():
    """P01 with one change: the reply names the page's link."""
    twe.expect_pass("G01", twe.run_stop("g01", page_repo("g01"), page_turn("Page: " + twe.PAGE_URL)))


def case_g02_code_form_link_passes():
    """G01 with the /code/artifact/ form of the same link: layout.artifact_id compares the id."""
    twe.expect_pass("G02", twe.run_stop("g02", page_repo("g02"), page_turn("Page: " + CODE_URL)))


def case_g03_queue_page_reply_with_its_own_link_passes():
    """The queue page, and the reply names its link."""
    root = queue_repo("g03")
    twe.expect_pass("G03", twe.run_stop("g03", root, page_turn("Page: " + twe.QUEUE_URL, url=twe.QUEUE_URL)))


def case_g04_read_only_turn_passes():
    """P01 with one change: the page is read, not written."""
    twe.expect_pass("G04", twe.run_stop("g04", page_repo("g04"), page_turn("Done.", action="get")))


def case_g05_write_in_an_earlier_turn_passes():
    """The write is in an earlier turn. The check reads this turn only, so the earlier write does not count."""
    records = ([twe.owner(twe.at(18, 40), "first turn")] + twe.page_write(twe.at(18, 45))
               + [twe.say(twe.at(18, 46), "Done.")]
               + [twe.owner(twe.at(19, 30), "second turn"), twe.say(twe.at(19, 31), "Done.")])
    twe.expect_pass("G05", twe.run_stop("g05", page_repo("g05"), records))


def case_g06_errored_write_passes():
    """P01 with one change: the write's result is an error, so nothing was written."""
    twe.expect_pass("G06", twe.run_stop("g06", page_repo("g06"), page_turn("Done.", is_error=True)))


def case_g07_write_to_another_artifact_passes():
    """P01 with one change: the turn writes to the reference artifact and to an artifact the page does not hold. Both
    writes are filtered out, so no link is owed. A crash in the link check passes with a fail-open note, so the run
    must print none."""
    records = ([twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19), url=twe.REF_URL)
               + twe.page_write(twe.at(19, 3), tid="w2", url=UNLISTED_URL, doc_id="fb-2")
               + [twe.say(twe.at(19, 5), "Done.")])
    p = twe.run_stop("g07", page_repo("g07"), records)
    twe.expect_pass("G07", p)
    note = twe.decision_of(p).get("systemMessage") or ""
    twe.check("G07: no fail-open note, so the link check did not crash", "page link not checked" not in note, note)


def case_g08_write_to_an_unexported_collection_passes():
    """P01 with one change: the write sets scratch/x, which no export list names, so the page does not export it."""
    records = [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19), collection=None, doc_id="scratch/x") + [
        twe.say(twe.at(19, 2), "Done.")]
    twe.expect_pass("G08", twe.run_stop("g08", page_repo("g08"), records))


def case_g09_repo_without_a_page_passes():
    """P01 in a repo with no waiting page: there is no link to print."""
    twe.expect_pass("G09", twe.run_stop("g09", no_page_repo("g09"), page_turn("Done.")))


def case_g10_another_session_is_the_writer_passes():
    """P01 with one change: the transcript names another session as the page writer."""
    twe.expect_pass("G10", twe.run_stop("g10", page_repo("g10"), page_turn("Done."), writer="session_other"))


def case_g11_empty_transcript_passes():
    """The empty state: a transcript file with no records."""
    twe.expect_pass("G11", twe.run_stop("g11", page_repo("g11"), None))


def case_g12_unreadable_transcript_passes():
    """The transcript path names no file. The check fails open, as export_check does."""
    twe.check("G12 scope: the transcript path names no file", not os.path.exists(MISSING), MISSING)
    twe.expect_pass("G12", twe.run_stop("g12", page_repo("g12"), None, transcript_path=MISSING))


def case_g13_full_size_turn_that_ends_with_the_link_passes():
    """P11 with one change: the last text of the full-size turn names the link."""
    records = [twe.owner(twe.at(18, 50))] + twe.page_write(twe.at(19)) + [
        twe.say(twe.at(19, 2), "filler %d" % k) for k in range(twe.FULL_SIZE)] + [
        twe.say(twe.at(19, 3), "Page: " + twe.PAGE_URL)]
    twe.expect_pass("G13", twe.run_stop("g13", page_repo("g13"), records))


# --------------------------------------------------------------------------- later wakes (A) and meta stamps (B)

def wake_records():
    """Three wakes after a reply: a task notification, a system reminder and a framed cross-session peer message.
    None starts a turn, and none is the owner's message."""
    peer = twe.rec(twe.at(19, 5), "user", "<cross-session-message>\nLane merged.\n</cross-session-message>")
    peer["origin"] = {"kind": "peer", "fromSession": "session_lane"}
    return [twe.rec(twe.at(19, 3), "user", TASK_NOTIFICATION_TAG + "\nLane done.\n"),
            twe.rec(twe.at(19, 4), "user", MACHINE_TAGS[0] + "\nA reminder.\n"), peer]


def case_a01_write_covered_by_a_linked_reply_passes_after_a_wake():
    """The write's reply named the link before three wakes, and the last reply after them names none. The write is
    covered by the linked reply, so no link is owed again."""
    records = page_turn("Link: " + twe.PAGE_URL) + wake_records() + [twe.say(twe.at(19, 6), "Lane merged.")]
    twe.expect_pass("A01", twe.run_stop("a01", page_repo("a01"), records))


def case_a02_write_after_a_covered_wake_still_blocks():
    """A01 with one change: the turn posts an item after the wake. That write is owed its own link."""
    records = (page_turn("Link: " + twe.PAGE_URL) + wake_records()
               + twe.page_write(twe.at(19, 6), tid="w2", doc_id="fb-2") + [twe.say(twe.at(19, 8), "Lane merged.")])
    expect_link_block("A02", twe.run_stop("a02", page_repo("a02"), records))


def case_b01_meta_page_update_with_nothing_to_do_passes():
    """A turn whose only page write stamps meta/page. The stamp is no item, so no link is owed."""
    records = ([twe.owner(twe.at(18, 50))]
               + twe.page_write(twe.at(19), action="update", collection=None, doc_id=None, path="meta/page")
               + [twe.say(twe.at(19, 2), "Nothing to do.")])
    twe.expect_pass("B01", twe.run_stop("b01", page_repo("b01"), records))


def case_b02_meta_stamp_with_an_item_write_still_blocks():
    """B01 with one change: an item is posted in the same turn, so that write is owed its link."""
    records = ([twe.owner(twe.at(18, 50))]
               + twe.page_write(twe.at(19), action="update", collection=None, doc_id=None, path="meta/page")
               + twe.page_write(twe.at(19, 2), tid="w2", doc_id="fb-2")
               + [twe.say(twe.at(19, 4), "Nothing to do.")])
    expect_link_block("B02", twe.run_stop("b02", page_repo("b02"), records))


def case_b03_groups_and_asks_writes_still_block():
    """Posting to the other exported collections is still a write that owes the link: groups and asks."""
    for collection in ("groups", "asks"):
        label = "b03-" + collection
        expect_link_block("B03 %s" % collection,
                          twe.run_stop(label, page_repo(label), page_turn("Nothing to do.", collection=collection,
                                                                          doc_id="x1")))


def case_b04_receipts_write_blocks():
    """B03 with one change: the write is a receipt, `receipts/x`. Receipts are exported, so they owe the link."""
    expect_link_block("B04", twe.run_stop("b04", page_repo("b04"), page_turn("Nothing to do.", collection=None,
                                                                            doc_id="receipts/x")))


def case_b05_receipts_write_with_the_link_passes():
    """B04 with one change: the reply names the page's link."""
    twe.expect_pass("B05", twe.run_stop("b05", page_repo("b05"), page_turn("Page: " + twe.PAGE_URL, collection=None,
                                                                          doc_id="receipts/x")))


# --------------------------------------------------------------------------- two account links (M)

LINK_A = "https://claude.ai/artifact/probe-page-a"  # the page's link in account acct-a
LINK_B = "https://claude.ai/artifact/probe-page-b"  # the page's link in account acct-b
UUID_A = "00000000-0000-4000-8000-00000000000a"  # a fake account UUID; the labels file maps it to acct-a
UUID_B = "00000000-0000-4000-8000-00000000000b"  # a fake account UUID; the labels file maps it to acct-b


def two_link_repo(name, origin=None):
    """A repo whose page has two account links: acct-a holds LINK_A and acct-b holds LINK_B. `origin`, when given, is
    the waiting entry's "hosted-origin"."""
    links = [{"account": "acct-a", "url": LINK_A}, {"account": "acct-b", "url": LINK_B}]
    data = json.loads(twe.registry(links=links))
    if origin is not None:
        next(a for a in data["artifacts"] if a["role"] == layout.WAITING_ROLE)["hosted-origin"] = origin
    return twe.roadmap_repo(name, [(twe.at(17), twe.item(twe.FOLDER, 1)), (twe.at(20), twe.item(twe.FOLDER, 2))],
                            extras=json.dumps(data))


def two_link_env():
    """This session is acct-a: CLAUDE_CODE_ACCOUNT_UUID names UUID_A, and the labels file maps it to acct-a, so
    layout reads the session's own link. Set in every run, so the caller's environment names no account."""
    cfg = os.path.join(twe.ROOT, "labels-two-link")
    os.makedirs(cfg, exist_ok=True)
    with open(os.path.join(cfg, "account-labels.json"), "w", encoding="utf-8") as handle:
        json.dump({UUID_A: "acct-a", UUID_B: "acct-b"}, handle)
    return {"CLAUDE_CODE_ACCOUNT_UUID": UUID_A, "CLAUDE_CONFIG_DIR": cfg}


def two_link_scope(name, root):
    """The scope of an M case, asserted before its subject: this session's link is LINK_A, and LINK_B is a link of the page."""
    twe.check(name + " scope: the session's link is LINK_A, and LINK_B is a link of the page",
              layout.waiting_page(root, "acct-a") == LINK_A and layout.is_waiting_page_url(root, LINK_B),
              layout.waiting_page(root, "acct-a"))


def case_m01_refusal_names_the_link_the_write_went_to():
    """The page has two account links, and this session is acct-a. The turn writes to acct-b's link, LINK_B, and its
    last reply names no link. The refusal must name LINK_B, the link written to, not the session's own LINK_A."""
    root = two_link_repo("m01")
    two_link_scope("M01", root)
    expect_link_block("M01", twe.run_stop("m01", root, page_turn("Done.", url=LINK_B), extra_env=two_link_env()),
                      named=LINK_B)


def case_m02_control_refusal_names_the_session_link_when_it_is_written_to():
    """M01 with one change: the turn writes to the session's own link, LINK_A, so the refusal names LINK_A."""
    root = two_link_repo("m02")
    two_link_scope("M02", root)
    expect_link_block("M02", twe.run_stop("m02", root, page_turn("Done.", url=LINK_A), extra_env=two_link_env()),
                      named=LINK_A)


def case_m03_reply_naming_the_written_link_passes():
    """M01 with one change: the reply names LINK_B, the link the turn wrote to. The written link answers the write, so
    nothing blocks. The session is acct-a, so the reply names no link of this session."""
    root = two_link_repo("m03")
    two_link_scope("M03", root)
    twe.expect_pass("M03", twe.run_stop("m03", root, page_turn("Page: " + LINK_B, url=LINK_B),
                                        extra_env=two_link_env()))


def case_m04_reply_naming_another_accounts_link_blocks():
    """M01 with one change: the turn writes to acct-b's link, LINK_B, and the last reply names acct-a's link, LINK_A.
    Another account's link does not answer the write, so the refusal names LINK_B."""
    root = two_link_repo("m04")
    two_link_scope("M04", root)
    expect_link_block("M04", twe.run_stop("m04", root, page_turn("Link: " + LINK_A, url=LINK_B),
                                          extra_env=two_link_env()), named=LINK_B)


def case_m05_two_unanswered_writes_name_both_links_newest_first():
    """Two writes in one turn: the first goes to acct-a's link, LINK_A, the second to acct-b's, LINK_B. With a reply
    that names no link, the refusal names both, the newest first. Control: with a reply that names LINK_A, the refusal
    names LINK_B alone."""
    root = two_link_repo("m05")
    two_link_scope("M05", root)
    writes = (twe.page_write(twe.at(19), tid="w1", url=LINK_A)
              + twe.page_write(twe.at(19, 3), tid="w2", url=LINK_B, doc_id="fb-2"))

    def reason_of(label, run, reply):
        records = [twe.owner(twe.at(18, 50))] + writes + [twe.say(twe.at(19, 5), reply)]
        obj = expect_link_block(label, twe.run_stop(run, root, records, extra_env=two_link_env()), named=LINK_B)
        return obj.get("reason") or ""

    reason = reason_of("M05", "m05", "Done.")
    twe.check("M05: the reason names the earlier unanswered link too", LINK_A in reason, reason)
    twe.check("M05: the reason names the newest write's link first",
              0 <= reason.find(LINK_B) < reason.find(LINK_A), reason)
    reason = reason_of("M05 answered", "m05a", "Link: " + LINK_A)
    twe.check("M05 answered: the reason names not the answered write's link", LINK_A not in reason, reason)


def case_m06_reply_in_the_other_url_form_of_the_written_link_passes():
    """M03 with one change: the turn writes to acct-a's link, LINK_A, and the reply names that same link in the
    /code/artifact/ form. layout.artifact_id compares the id, so the reply answers the write."""
    root = two_link_repo("m06")
    two_link_scope("M06", root)
    code_a = LINK_A.replace("/artifact/", "/code/artifact/")
    twe.expect_pass("M06", twe.run_stop("m06", root, page_turn("Page: " + code_a, url=LINK_A),
                                        extra_env=two_link_env()))


def case_m07_with_a_hosted_origin_a_newer_link_answers_no_older_write():
    """The turn writes to LINK_A, then to LINK_B, and the reply names LINK_B alone. While a hosted address also serves
    the page, each claude.ai write needs its own link, so the refusal names LINK_A. Control: with no "hosted-origin"
    key, the newer write's link answers both writes."""
    writes = (twe.page_write(twe.at(19), tid="w1", url=LINK_A)
              + twe.page_write(twe.at(19, 3), tid="w2", url=LINK_B, doc_id="fb-2"))
    records = [twe.owner(twe.at(18, 50))] + writes + [twe.say(twe.at(19, 5), "Link: " + LINK_B)]
    root = two_link_repo("m07", origin=HOSTED)
    two_link_scope("M07", root)
    twe.check("M07 scope: the hosted origin is read", layout.hosted_origin(root) == HOSTED, layout.hosted_origin(root))
    expect_link_block("M07", twe.run_stop("m07", root, records, extra_env=two_link_env()), named=LINK_A)
    twe.expect_pass("M07 no origin key", twe.run_stop("m07n", two_link_repo("m07n"), records,
                                                      extra_env=two_link_env()))


CASES = (
    case_p01_writes_page_reply_lacks_id_blocks,
    case_p02_update_of_the_page_blocks,
    case_p03_batch_write_blocks,
    case_p04_delete_of_an_exported_collection_blocks,
    case_p05_link_only_in_an_earlier_text_blocks,
    case_p06_link_only_in_the_previous_turn_blocks,
    case_p07_machine_notice_does_not_start_a_turn_blocks,
    case_p08_reply_links_another_artifact_blocks,
    case_p09_reply_links_an_id_that_only_starts_with_the_page_id_blocks,
    case_p10_queue_page_reply_with_the_old_id_blocks,
    case_p11_full_size_turn_with_no_link_blocks,
    case_p12_link_refusal_ends_with_the_correction_tail,
    case_h01_write_to_the_hosted_address_is_a_page_write,
    case_p13_store_write_reply_lacks_link_blocks,
    case_h02_a_marked_repos_hosted_link_pays_and_no_other,
    case_g01_reply_with_the_link_passes,
    case_g02_code_form_link_passes,
    case_g03_queue_page_reply_with_its_own_link_passes,
    case_g04_read_only_turn_passes,
    case_g05_write_in_an_earlier_turn_passes,
    case_g06_errored_write_passes,
    case_g07_write_to_another_artifact_passes,
    case_g08_write_to_an_unexported_collection_passes,
    case_g09_repo_without_a_page_passes,
    case_g10_another_session_is_the_writer_passes,
    case_g11_empty_transcript_passes,
    case_g12_unreadable_transcript_passes,
    case_g13_full_size_turn_that_ends_with_the_link_passes,
    case_a01_write_covered_by_a_linked_reply_passes_after_a_wake,
    case_a02_write_after_a_covered_wake_still_blocks,
    case_b01_meta_page_update_with_nothing_to_do_passes,
    case_b02_meta_stamp_with_an_item_write_still_blocks,
    case_b03_groups_and_asks_writes_still_block,
    case_b04_receipts_write_blocks,
    case_b05_receipts_write_with_the_link_passes,
    case_m01_refusal_names_the_link_the_write_went_to,
    case_m02_control_refusal_names_the_session_link_when_it_is_written_to,
    case_m03_reply_naming_the_written_link_passes,
    case_m04_reply_naming_another_accounts_link_blocks,
    case_m05_two_unanswered_writes_name_both_links_newest_first,
    case_m06_reply_in_the_other_url_form_of_the_written_link_passes,
    case_m07_with_a_hosted_origin_a_newer_link_answers_no_older_write,
)


def selected():
    """The cases to run: all of them, or with CASE_ONLY set, those whose name holds its text."""
    only = os.environ.get("CASE_ONLY", "")
    return tuple(case for case in CASES if only in case.__name__)


def main():
    cases = selected()
    if case_runner_test.no_cases_exit(cases, "test_page_link_check"):
        return 1
    try:
        for case in cases:
            twe.run_case(case)
    finally:
        shutil.rmtree(twe.ROOT, ignore_errors=True)
    if twe.RED_CASES:
        print("test_page_link_check FAIL: %d of %d cases red" % (len(twe.RED_CASES), len(cases)))
        print("red: " + ", ".join(twe.RED_CASES))
        return 1
    print("test_page_link_check PASS: all %d cases green" % len(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
