#!/usr/bin/env python3
"""Cases for hooks/ruling_home.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_ruling_home.py

Each case builds a temp transcript file, a temp `memory` folder beside it, and, where a
home: value needs a git answer, a temp git repo (used as the hook's `cwd`). Most cases call
`ruling_home.run(hook)` directly and read back the block reason string (empty string means
"print nothing"); a few run `main()` itself, as a real subprocess, to prove the fail-open
contract end to end.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

from test_decision_watch import (_git, assistant_record, human_record, make_repo, write,
                                 write_transcript)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)
MODULE_PATH = os.environ.get("RULING_HOME_UNDER_TEST") or os.path.join(HERE, "ruling_home.py")

_spec = importlib.util.spec_from_file_location("ruling_home_under_test", MODULE_PATH)
rh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rh)

ROOT = tempfile.mkdtemp(prefix="ruling_home_cases_", dir=_test_temp.run_folder())
FAILED = []

T0 = "2026-09-24T10:00:00.000Z"
OLD_MTIME = 946684800  # 2000-01-01, well before T0 regardless of the machine's real clock
FRESH_MTIME = 1790244010  # 2026-09-24T10:00:10Z, 10 seconds after T0


def check(name, condition, detail=""):
    if condition:
        print("PASS: %s" % name)
    else:
        FAILED.append(name)
        print("FAIL: %s  %s" % (name, detail))


def commit_all(repo, msg="init"):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


def write_tool_use(target_path):
    return {"type": "tool_use", "name": "Write", "input": {"file_path": target_path, "content": "x"}}


def bash_tool_use(command, tool="Bash"):
    return {"type": "tool_use", "name": tool, "input": {"command": command}}


def _new_session_at(base, name):
    """A transcript directory, separate from any git repo, the way a real Claude Code
    session lays it out: transcript.jsonl beside a memory/ folder."""
    session_dir = os.path.join(base, name)
    os.makedirs(session_dir, exist_ok=True)
    memory_dir = os.path.join(session_dir, "memory")
    os.makedirs(memory_dir, exist_ok=True)
    return session_dir, memory_dir


def new_session(name):
    return _new_session_at(ROOT, name)


# --------------------------------------------------------------------------- case a
# A written memory section with no home: line at all: blocks.

def case_a_no_home_line():
    # Rows: (row id, file text, mtime or None). mtime plays no part in the verdict, so the old row
    # reaches the same tool-use branch as the fresh one. A Write tool use names the file in both.
    for prefix, text, mtime in (
        ("case_a", "# Note\n\nSomething happened, no home line here.\n", None),
        ("tool_use_alone_old_mtime", "# Note\n\nNo home line.\n", OLD_MTIME),
    ):
        session_dir, memory_dir = new_session(prefix)
        mem_path = os.path.join(memory_dir, "notes.md")
        write(mem_path, text)
        if mtime is not None:
            os.utime(mem_path, (mtime, mtime))
        records = [
            human_record("do the thing", T0),
            assistant_record(tool_use=write_tool_use(mem_path)),
        ]
        path = write_transcript(session_dir, records)
        hook = {"transcript_path": path, "cwd": ROOT}
        reason = rh.run(hook)
        check(prefix + ": blocks", bool(reason), reason)
        check(prefix + ": names the file", "notes.md" in reason, reason)
        check(prefix + ": names the section", "Note" in reason, reason)


# --------------------------------------------------------------------------- case b
# home: process-only passes.

def case_b_process_only_passes():
    session_dir, memory_dir = new_session("case_b")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nSomething happened.\n\nhome: process-only\n")
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("case_b: silent", reason == "", reason)


# --------------------------------------------------------------------------- case c
# home: <path a ref's tree holds now> passes. home: <path in no ref> blocks (an
# uncommitted file does not count).

def case_c_ref_vs_uncommitted():
    repo = make_repo("case_c_repo")
    write(os.path.join(repo, "decisions", "committed.md"), "# A committed decision\n")
    commit_all(repo)
    write(os.path.join(repo, "decisions", "uncommitted.md"), "# Not yet committed\n")
    # uncommitted.md exists on disk but was never `git add`+committed: no ref's tree holds it.

    session_dir, memory_dir = new_session("case_c")
    good_path = os.path.join(memory_dir, "good.md")
    bad_path = os.path.join(memory_dir, "bad.md")
    write(good_path, "# Ruling\n\nhome: decisions/committed.md\n")
    write(bad_path, "# Ruling\n\nhome: decisions/uncommitted.md\n")
    records = [
        human_record("file the rulings", T0),
        assistant_record(tool_use=write_tool_use(good_path)),
        assistant_record(tool_use=write_tool_use(bad_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": repo}
    reason = rh.run(hook)
    check("case_c: blocks", bool(reason), reason)
    check("case_c: names only the unresolved file", "bad.md" in reason and "good.md" not in reason, reason)


# --------------------------------------------------------------------------- case d
# Finding 1's red/green case: a peer session's fresh write, with none of THIS session's
# own tool uses naming it, must stay silent. mtime plays no part any more, so a FRESH
# mtime with no tool use must be just as silent as an old one.

def case_d_peer_fresh_write_no_tool_use_silent():
    session_dir, memory_dir = new_session("case_d")
    mem_path = os.path.join(memory_dir, "peer.md")
    write(mem_path, "# Peer note\n\nNo home line, and no tool use of mine touched this.\n")
    records = [human_record("do something unrelated", T0)]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("case_d: silent, peer write with no tool use ignored", reason == "", reason)


# --------------------------------------------------------------------------- case e
# MEMORY.md, the index, is always ignored, even when a tool use names it.

def case_e_memory_md_ignored():
    session_dir, memory_dir = new_session("case_e")
    mem_path = os.path.join(memory_dir, "MEMORY.md")
    write(mem_path, "# Index\n\nNo home line here either.\n")
    records = [
        human_record("update the index", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("case_e: MEMORY.md silent", reason == "", reason)


# --------------------------------------------------------------------------- case f
# No memory folder at all beside the transcript: silent.

def case_f_no_memory_folder():
    session_dir = os.path.join(ROOT, "case_f")
    os.makedirs(session_dir, exist_ok=True)
    records = [human_record("hi", T0)]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("case_f: no memory folder, silent", reason == "", reason)


# --------------------------------------------------------------------------- case g
# stop_hook_active set: silent, even with a clear violation.

def case_g_stop_hook_active():
    session_dir, memory_dir = new_session("case_g")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nNo home line.\n")
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT, "stop_hook_active": True}
    reason = rh.run(hook)
    check("case_g: stop_hook_active, silent", reason == "", reason)


# --------------------------------------------------------------------------- case h
# Two sections, one with a home and one without: blocks, and names only the second.

def case_h_two_sections_one_missing():
    session_dir, memory_dir = new_session("case_h")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(
        mem_path,
        "# First\n\nhome: process-only\n\n# Second\n\nNo home line here.\n",
    )
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("case_h: blocks", bool(reason), reason)
    check("case_h: names the second section", "Second" in reason, reason)
    check("case_h: does not name the first section", "First" not in reason, reason)


# --------------------------------------------------------------------------- idle turn
# THE CHEAP EXIT. Only this turn's records are read, from the tail of the transcript. A
# transcript whose whole-file reader raises must not matter on an idle turn, and a turn
# that wrote a memory file must still block (the known-bad half of the pair).

def case_idle_turn_never_parses_the_whole_transcript():
    rh._ensure_transcript_helpers()
    real = rh.read_transcript

    def boom(_path):
        raise AssertionError("the whole transcript was parsed")
    session_dir, memory_dir = new_session("case_idle_tail_only")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nNo home line.\n")
    old_turn = [human_record("write a note", T0), assistant_record(tool_use=write_tool_use(mem_path)),
                human_record("thanks", "2026-09-24T11:00:00.000Z"), assistant_record(text="You are welcome.")]
    hook = {"transcript_path": write_transcript(session_dir, old_turn), "cwd": ROOT}
    rh.read_transcript = boom
    try:
        idle = rh.run(hook)
    finally:
        rh.read_transcript = real
    check("idle_tail_only: an earlier turn's memory write is not reported", idle == "", idle)
    new_turn = old_turn + [assistant_record(tool_use=write_tool_use(mem_path))]
    hook = {"transcript_path": write_transcript(session_dir, new_turn), "cwd": ROOT}
    reason = rh.run(hook)
    check("idle_tail_only: this turn's memory write still blocks", "notes.md" in reason, reason)


# ---------------------------------------------------------------------------
# The Bash path, naming a specific file: a FRESH mtime, a Bash command naming that one
# file, blocks that file and only that file.

def case_bash_names_specific_file():
    # A PowerShell call that writes the memory folder counts as a Bash call does.
    for tool, command in (("Bash", "cat %s"), ("PowerShell", "Set-Content -Path %s -Value x")):
        label = "%s_specific" % tool.lower()
        session_dir, memory_dir = new_session("case_" + label)
        named_path = os.path.join(memory_dir, "named.md")
        other_path = os.path.join(memory_dir, "other.md")
        write(named_path, "# Note\n\nNo home line.\n")
        write(other_path, "# Note\n\nNo home line either.\n")
        os.utime(named_path, (FRESH_MTIME, FRESH_MTIME))
        os.utime(other_path, (FRESH_MTIME, FRESH_MTIME))
        records = [
            human_record("update the named note", T0),
            assistant_record(tool_use=bash_tool_use(command % named_path, tool)),
        ]
        path = write_transcript(session_dir, records)
        hook = {"transcript_path": path, "cwd": ROOT}
        reason = rh.run(hook) or ""
        # Both names are written whole: a mutant row names the PowerShell one.
        check("powershell_specific: blocks" if tool == "PowerShell" else "bash_specific: blocks", bool(reason), reason)
        check("%s: names the file the command named" % label, "named.md" in reason, reason)
        check("%s: does not name the other file" % label, "other.md" not in reason, reason)


# ---------------------------------------------------------------------------
# The Bash path, naming only the folder: every .md file in it counts, each still checked on
# its own FRESH mtime.

def case_bash_names_folder_only():
    session_dir, memory_dir = new_session("case_bash_folder")
    missing_home = os.path.join(memory_dir, "missing.md")
    has_home = os.path.join(memory_dir, "has_home.md")
    write(missing_home, "# Note\n\nNo home line.\n")
    write(has_home, "# Note\n\nhome: process-only\n")
    os.utime(missing_home, (FRESH_MTIME, FRESH_MTIME))
    os.utime(has_home, (FRESH_MTIME, FRESH_MTIME))
    records = [
        human_record("look through the memory folder", T0),
        assistant_record(tool_use=bash_tool_use("ls %s" % memory_dir)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("bash_folder: blocks", bool(reason), reason)
    check("bash_folder: names the file missing a home", "missing.md" in reason, reason)
    check("bash_folder: does not name the resolved file", "has_home.md" not in reason, reason)


# ---------------------------------------------------------------------------
# A read (`cat`/`ls`) never changes mtime. An OLD file a Bash command reads must stay
# silent, whether named specifically or only through the folder.

def case_bash_read_only_old_files_silent():
    # Rows: (row id, session slug, command template). The template takes the file ("mem") or the
    # folder ("folder"), so a cat of the named file and an ls of its folder are two rows.
    for label, slug, template in (
        ("bash_read_only_named: silent", "case_bash_read_only", "cat %(mem)s"),
        ("bash_ls_folder_old_files: silent", "case_bash_ls_old", "ls %(folder)s"),
    ):
        session_dir, memory_dir = new_session(slug)
        mem_path = os.path.join(memory_dir, "old.md")
        write(mem_path, "# Note\n\nNo home line.\n")
        os.utime(mem_path, (OLD_MTIME, OLD_MTIME))
        command = template % {"mem": mem_path, "folder": memory_dir}
        records = [
            human_record("check the note", T0),
            assistant_record(tool_use=bash_tool_use(command)),
        ]
        path = write_transcript(session_dir, records)
        hook = {"transcript_path": path, "cwd": ROOT}
        reason = rh.run(hook)
        check(label, reason == "", reason)


# ---------------------------------------------------------------------------
# The folder is also named through its ~ and $HOME forms.

def case_bash_names_folder_tilde_and_home_forms():
    fake_home = os.path.join(ROOT, "fake_home_for_tilde")
    os.makedirs(fake_home, exist_ok=True)
    prior_home = os.environ.get("HOME")
    os.environ["HOME"] = fake_home
    try:
        for label, form in (("tilde", "~"), ("dollar_home", "$HOME")):
            session_dir, memory_dir = _new_session_at(fake_home, "case_%s" % label)
            mem_path = os.path.join(memory_dir, "notes.md")
            write(mem_path, "# Note\n\nNo home line.\n")
            os.utime(mem_path, (FRESH_MTIME, FRESH_MTIME))
            rel = os.path.relpath(memory_dir, fake_home).replace(os.sep, "/")
            records = [
                human_record("check it", T0),
                assistant_record(tool_use=bash_tool_use("ls %s/%s" % (form, rel))),
            ]
            path = write_transcript(session_dir, records)
            hook = {"transcript_path": path, "cwd": ROOT}
            reason = rh.run(hook)
            check("bash_folder_%s: blocks" % label, bool(reason), reason)
            check("bash_folder_%s: names the file" % label, "notes.md" in reason, reason)
    finally:
        if prior_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = prior_home


# ---------------------------------------------------------------------------
# A file-name match is a whole path component, never a bare substring: a Bash write to
# data.md must not mark a.md.

def case_bash_whole_component_not_substring():
    check(
        "whole_component: unit, a.md does not match inside data.md",
        not rh._names_whole_component("cat memory/data.md", "a.md"),
    )
    check(
        "whole_component: unit, data.md matches itself",
        rh._names_whole_component("cat memory/data.md", "data.md"),
    )

    session_dir, memory_dir = new_session("case_whole_component")
    a_path = os.path.join(memory_dir, "a.md")
    data_path = os.path.join(memory_dir, "data.md")
    write(a_path, "# Note\n\nNo home line.\n")
    write(data_path, "# Note\n\nNo home line either.\n")
    os.utime(a_path, (FRESH_MTIME, FRESH_MTIME))
    os.utime(data_path, (FRESH_MTIME, FRESH_MTIME))
    records = [
        human_record("update data", T0),
        assistant_record(tool_use=bash_tool_use("cat %s" % data_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    prefix = "Ruling home: this turn's memory names no tracked home for "
    check("whole_component: reason has the expected shape", reason.startswith(prefix), reason)
    check("whole_component: the reason cites decision memory-is-never-a-rulings-only-home",
          "decision memory-is-never-a-rulings-only-home" in reason, reason)
    named_part = reason[len(prefix):].split(". Each written section")[0]
    entries = named_part.split("; ")
    check("whole_component: exactly data.md named, not a.md", entries == ["data.md (Note)"], entries)


# ---------------------------------------------------------------------------
# A home value that is no home is refused: every absolute path (even one that exists on disk),
# ".", "..", a path that leaves the repo, git pathspec-magic values, and a directory with or
# without a trailing slash. Rows: (row id, home value, cwd). The row id prints on FAIL.

def case_values_that_are_no_home():
    real_target = os.path.join(ROOT, "a_real_brief.md")
    write(real_target, "some brief text\n")
    repo = make_repo("case_invalid_home_repo")
    write(os.path.join(repo, "decisions", "real.md"), "# Real\n")
    commit_all(repo)
    rows = (
        ("absolute_value_refused", real_target, ROOT),
        # A tracked file in the repo, named by its absolute path. git also refuses the value, so
        # this row does not isolate the isabs check on its own.
        ("absolute_value_refused_in_repo", os.path.join(repo, "decisions", "real.md"), repo),
        ("refuses_dot", ".", repo),
        ("refuses_dotdot", "..", repo),
        ("refuses_leaves_repo", "../outside.md", repo),
        ("refuses_glob_star", "*", repo),
        ("refuses_glob_syntax", ":(glob)**", repo),
        ("dir_not_home_no_slash", "decisions", repo),
        ("dir_not_home_trailing_slash", "decisions/", repo),
    )
    for label, value, cwd in rows:
        session_dir, memory_dir = new_session("case_invalid_%s" % label)
        mem_path = os.path.join(memory_dir, "notes.md")
        write(mem_path, "# Note\n\nhome: %s\n" % value)
        records = [
            human_record("file it", T0),
            assistant_record(tool_use=write_tool_use(mem_path)),
        ]
        path = write_transcript(session_dir, records)
        hook = {"transcript_path": path, "cwd": cwd}
        reason = rh.run(hook)
        check("%s: blocks" % label, bool(reason), reason)


# ---------------------------------------------------------------------------
# A fenced code block can hold text that LOOKS like a heading and a home-less section. A
# fence-blind reader would split on it and wrongly block; the real, single section already
# carries its own real home: line and must read as silent.

def case_fence_hides_fake_content():
    session_dir, memory_dir = new_session("case_fence")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(
        mem_path,
        "# Real heading\n\n"
        "home: process-only\n\n"
        "```\n"
        "# fake heading inside fence\n"
        "no home line in here at all\n"
        "```\n",
    )
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("fence: silent, the fenced fake heading is not a real section", reason == "", reason)


# ---------------------------------------------------------------------------
# A home: line that exists ONLY inside a fence, with real prose outside it, must still
# block: a fenced home never counts as the section's own home.

def case_home_only_inside_fence_blocks():
    session_dir, memory_dir = new_session("case_fence_only_home")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(
        mem_path,
        "# Note\n\nSome real prose here, but the only home: line is fenced below.\n\n"
        "```\n"
        "home: process-only\n"
        "```\n",
    )
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("home_only_inside_fence: blocks", bool(reason), reason)
    check("home_only_inside_fence: names the section", "Note" in reason, reason)


# ---------------------------------------------------------------------------
# A home: key in the YAML frontmatter counts for the section before the first heading.

def case_frontmatter_home_passes():
    session_dir, memory_dir = new_session("case_frontmatter")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(
        mem_path,
        "---\nhome: process-only\n---\n\nSome notes, no heading, no home line in the body.\n",
    )
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("frontmatter_home: silent", reason == "", reason)


# ---------------------------------------------------------------------------
# A value wrapped in one pair of backticks or quotes is accepted, unwrapped. The remedy
# prints process-only with no quotes, as plain text.

def case_wrapped_value_and_remedy_wording():
    for label, home_line in (
        ("backtick", "home: `process-only`"),
        ("double_quote", 'home: "process-only"'),
        ("single_quote", "home: 'process-only'"),
    ):
        session_dir, memory_dir = new_session("case_wrap_%s" % label)
        mem_path = os.path.join(memory_dir, "notes.md")
        write(mem_path, "# Note\n\n%s\n" % home_line)
        records = [
            human_record("do the thing", T0),
            assistant_record(tool_use=write_tool_use(mem_path)),
        ]
        path = write_transcript(session_dir, records)
        hook = {"transcript_path": path, "cwd": ROOT}
        reason = rh.run(hook)
        check("wrap_%s: silent" % label, reason == "", reason)

    session_dir, memory_dir = new_session("case_remedy_wording")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nNo home line.\n")
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    reason = rh.run({"transcript_path": path, "cwd": ROOT})
    check("remedy_wording: names process-only as plain text", "plain text, in the section body" in reason, reason)
    check("remedy_wording: process-only appears bare", "process-only" in reason, reason)
    check("remedy_wording: not single-quoted", "'process-only'" not in reason, reason)
    check("remedy_wording: not double-quoted", '"process-only"' not in reason, reason)


# ---------------------------------------------------------------------------
# A git non-zero exit for one value (a syntactically fine path no ref's tree holds) must
# not turn off the OTHER section's own finding.

def case_git_failure_for_one_value_keeps_other_findings():
    repo = make_repo("case_git_failure_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)

    session_dir, memory_dir = new_session("case_git_failure")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(
        mem_path,
        "# Never existed\n\nhome: decisions/never-existed.md\n\n"
        "# No home at all\n\nNo home line here.\n",
    )
    records = [
        human_record("file it", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": repo}
    reason = rh.run(hook)
    check("git_failure_keeps_others: blocks", bool(reason), reason)
    check("git_failure_keeps_others: names the unresolved-value section", "Never existed" in reason, reason)
    check("git_failure_keeps_others: names the missing-home section too", "No home at all" in reason, reason)


# --------------------------------------------------------------------------- decision item 5
# A deleted path resolves through no ref. A local branch that is not pushed still counts. A ledger ref is no
# home: after `refs/heads/` or `refs/remotes/<remote>/`, a name that starts with `ledger/` or `archive/ledger/`
# (archived copies, numbered or not) is dropped. A lane branch with a `ledger` folder under another name still counts.

def ref_holding(repo, ref, rel):
    """Points `ref` at a commit that adds `rel` to main's tree and nothing else. The commit is made on a detached
    HEAD, so no branch name is left behind that could hold the file."""
    _git(repo, "checkout", "-q", "--detach")
    write(os.path.join(repo, *rel.split("/")), "only on %s\n" % ref)
    commit_all(repo, "add %s" % rel)
    _git(repo, "update-ref", ref, "HEAD")
    _git(repo, "checkout", "-q", "-")


def case_deleted_path_and_unpushed_branch():
    repo = make_repo("case_branches_repo")
    write(os.path.join(repo, "gone.md"), "will be deleted\n")
    commit_all(repo)
    os.remove(os.path.join(repo, "gone.md"))
    commit_all(repo, "delete gone.md")

    _git(repo, "checkout", "-q", "-b", "side-branch")
    write(os.path.join(repo, "only-on-side.md"), "only here\n")
    commit_all(repo, "add only-on-side.md")
    _git(repo, "checkout", "-q", "-")

    # One file per ref, so each check has one cause. The ledger refs refuse; the near name and the lane
    # branches, whose names hold a `ledger` folder below their own first segment, still resolve.
    ref_holding(repo, "refs/heads/ledger/x", "ledger-head.md")
    ref_holding(repo, "refs/remotes/origin/ledger/x", "ledger-remote.md")
    ref_holding(repo, "refs/remotes/origin/archive/ledger/x", "ledger-archive.md")
    ref_holding(repo, "refs/remotes/origin/archive/ledger/x-1", "ledger-numbered.md")
    ref_holding(repo, "refs/heads/ledger-notes", "ledger-notes.md")
    ref_holding(repo, "refs/heads/fix/ledger/x", "fix-branch-home.md")
    ref_holding(repo, "refs/remotes/fork/fix/ledger/x", "fork-branch-home.md")

    session_dir, memory_dir = new_session("case_branches")
    deleted_path = os.path.join(memory_dir, "deleted.md")
    side_path = os.path.join(memory_dir, "side.md")
    write(deleted_path, "# Ruling\n\nhome: gone.md\n")
    write(side_path, "# Ruling\n\nhome: only-on-side.md\n")
    records = [
        human_record("file both", T0),
        assistant_record(tool_use=write_tool_use(deleted_path)),
        assistant_record(tool_use=write_tool_use(side_path)),
    ]
    ledger_rulings = {  # memory file: the home it names
        "ledger-head-ruling.md": "ledger-head.md",
        "ledger-remote-ruling.md": "ledger-remote.md",
        "ledger-archive-ruling.md": "ledger-archive.md",
        "ledger-numbered-ruling.md": "ledger-numbered.md",
        "ledger-near-ruling.md": "ledger-notes.md",
        "fix-branch-ruling.md": "fix-branch-home.md",
        "fork-branch-ruling.md": "fork-branch-home.md",
    }
    for name, home in ledger_rulings.items():
        ruling_path = os.path.join(memory_dir, name)
        write(ruling_path, "# Ruling\n\nhome: %s\n" % home)
        records.append(assistant_record(tool_use=write_tool_use(ruling_path)))
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": repo}
    reason = rh.run(hook)
    check("deleted_path: blocks (deleted.md, not resolved)", "deleted.md" in reason, reason)
    check("unpushed_branch: side.md resolves, not named", "side.md" not in reason, reason)
    check("ledger_head: a home only on refs/heads/ledger/x refuses, its memory file is named",
          "ledger-head-ruling.md" in reason, reason)
    check("ledger_remote: a home only on refs/remotes/origin/ledger/x refuses, its memory file is named",
          "ledger-remote-ruling.md" in reason, reason)
    check("ledger_archive: a home only on an archived ledger ref refuses, its memory file is named",
          "ledger-archive-ruling.md" in reason, reason)
    check("ledger_archive_numbered: a home only on an archived ledger ref with a -1 suffix refuses, named",
          "ledger-numbered-ruling.md" in reason, reason)
    check("near_name_branch: a home on refs/heads/ledger-notes still resolves, not named",
          "ledger-near-ruling.md" not in reason, reason)
    check("lane_branch: a home only on refs/heads/fix/ledger/x still resolves, not named",
          "fix-branch-ruling.md" not in reason, reason)
    check("lane_remote: a home only on refs/remotes/fork/fix/ledger/x still resolves, not named",
          "fork-branch-ruling.md" not in reason, reason)


# ---------------------------------------------------------------------------
# One value, several refs, ONE git process (a batch-check call), not one process per ref.

def case_batch_check_single_process_call():
    repo = make_repo("case_batch_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    _git(repo, "checkout", "-q", "-b", "side-branch-2")
    write(os.path.join(repo, "y.md"), "hello2\n")
    commit_all(repo, "side add")
    _git(repo, "checkout", "-q", "-")

    refs = rh._list_refs(repo)
    check("batch_check: at least two refs to test with", len(refs) >= 2, refs)

    calls = {"cat_file": []}
    real_run_git = rh._run_git

    def counting_run_git(cwd, args, input_text=None):
        if args and args[0] == "cat-file":
            calls["cat_file"].append([ln for ln in (input_text or "").splitlines() if ln])
        return real_run_git(cwd, args, input_text=input_text)

    rh._run_git = counting_run_git
    try:
        # y.md is on side-branch-2 only: a miss on the fast refs, then the slow path's one all-refs read.
        resolved = rh.resolve_values(["y.md"], repo)["y.md"]
    finally:
        rh._run_git = real_run_git
    check("batch_check: resolves", resolved is True, resolved)
    all_refs = [lines for lines in calls["cat_file"] if any("side-branch-2" in ln for ln in lines)]
    check("batch_check: exactly one cat-file process names every ref", len(all_refs) == 1
          and len(all_refs[0]) == len(refs), calls)


# --------------------------------------------------------------------------- post-review fix 1
# One memory file that is not UTF-8 must not lose the other written file's own findings, and
# must not stand the whole hook down either.

def case_unreadable_file_skipped_others_still_reported():
    session_dir, memory_dir = new_session("case_unreadable")
    bad_path = os.path.join(memory_dir, "bad.md")
    good_path = os.path.join(memory_dir, "notes.md")
    with open(bad_path, "wb") as f:
        f.write(b"# Note\n\n\xff\xfe not valid utf-8 \x80\x81\n")
    write(good_path, "# Note\n\nNo home line.\n")
    records = [
        human_record("file both", T0),
        assistant_record(tool_use=write_tool_use(bad_path)),
        assistant_record(tool_use=write_tool_use(good_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": ROOT}
    reason = rh.run(hook)
    check("unreadable_file_skipped: blocks on the readable file", bool(reason), reason)
    check("unreadable_file_skipped: names the good file", "notes.md" in reason, reason)


# --------------------------------------------------------------------------- post-review fix 2
# batch-check's "missing" line echoes the input verbatim. A home: value that itself contains
# the word "blob" must not be misread as a resolved blob.

def case_batch_check_missing_echo_not_mistaken_for_blob():
    repo = make_repo("case_missing_echo_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)

    session_dir, memory_dir = new_session("case_missing_echo")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nhome: nothere blob\n")
    records = [
        human_record("file it", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    hook = {"transcript_path": path, "cwd": repo}
    reason = rh.run(hook)
    check("missing_echo_not_blob: blocks", bool(reason), reason)


# --------------------------------------------------------------------------- the fast refs
# A home on main, or on the record branch a step lives on, takes no all-refs batch: one cat-file
# against the fast refs answers it. Every git read here goes through ruling_home._run_git, so a
# case counts the reads a call makes by wrapping that one name.

def main_repo(name):
    """A repo whose one branch is `main` whatever git's default branch is, so the fast refs name it."""
    repo = make_repo(name)
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    return repo


def git_calls_during(fn):
    """(fn's result, [(verb, input lines, limit)]) for each for-each-ref and cat-file fn makes, in order. A for-each-ref
    has no input lines; a cat-file's input lines are its `<ref>:<path>` lines. The limit is the seconds the caller
    passed, GIT_TIMEOUT when it passed none (_batch_types passes none for the default limit)."""
    seen = []
    real_run_git = rh._run_git

    def counting_run_git(cwd, args, input_text=None, timeout=None):
        if args and args[0] in ("for-each-ref", "cat-file"):
            limit = timeout if timeout is not None else rh.GIT_TIMEOUT
            seen.append((args[0], [ln for ln in (input_text or "").splitlines() if ln], limit))
        return real_run_git(cwd, args, input_text=input_text, timeout=timeout)

    rh._run_git = counting_run_git
    try:
        return fn(), seen
    finally:
        rh._run_git = real_run_git


def git_reads_during(fn):
    """(fn's result, [(verb, input lines)]) for each for-each-ref and cat-file fn makes: git_calls_during without
    the limits, so a case that reads only verbs and lines sees what it always saw."""
    result, calls = git_calls_during(fn)
    return result, [(verb, lines) for verb, lines, _ in calls]


def all_refs_reads(calls):
    """(input lines, limit) of each cat-file after a for-each-ref: the all-refs reads of the slow path, in order."""
    reads, listed = [], False
    for verb, lines, limit in calls:
        if verb == "for-each-ref":
            listed = True
        elif verb == "cat-file" and listed:
            reads.append((lines, limit))
    return reads


def case_value_on_main_skips_the_all_refs_batch():
    repo = main_repo("case_main_fast_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    _git(repo, "branch", "side-a")
    _git(repo, "branch", "side-b")
    check("value_on_main: scope, the repo has three refs for an all-refs batch to list",
          len(rh._list_refs(repo)) >= 3, rh._list_refs(repo))
    resolved, reads = git_reads_during(lambda: rh.value_resolves("x.md", repo))
    verbs = [verb for verb, _ in reads]
    cat_inputs = [lines for verb, lines in reads if verb == "cat-file"]
    check("value_on_main: resolves", resolved is True, resolved)
    check("value_on_main: no for-each-ref, so no all-refs batch", "for-each-ref" not in verbs, reads)
    check("value_on_main: one cat-file of at most two refs", len(cat_inputs) == 1 and len(cat_inputs[0]) <= 2,
          reads)


def case_value_only_on_side_branch_still_resolves():
    repo = main_repo("case_side_only_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    _git(repo, "checkout", "-q", "-b", "side-only")
    write(os.path.join(repo, "only-here.md"), "side\n")
    commit_all(repo, "side only")
    _git(repo, "checkout", "-q", "main")
    check("side_only: scope, the file is absent from main's tree",
          not os.path.exists(os.path.join(repo, "only-here.md")))
    resolved = rh.value_resolves("only-here.md", repo)
    check("side_only: a home on a side branch still resolves", resolved is True, resolved)


def case_missing_value_still_false():
    repo = main_repo("case_missing_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    _git(repo, "branch", "side-missing")
    resolved = rh.value_resolves("nowhere.md", repo)
    check("missing: a home on no branch is still false", resolved is False, resolved)


def case_step_homed_value_skips_the_all_refs_batch():
    import ruled_store  # lint/ruled_store.py: the record branch refs (record_refs) and the step folder (STEP_DIR)
    repo = main_repo("case_step_fast_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    step_path = ruled_store.STEP_DIR + "wheel-speed.json"
    origin_ref = ruled_store.record_refs(repo)[0][0]  # the default key names roadmap
    _git(repo, "checkout", "-q", "-b", "roadmap-work")
    write(os.path.join(repo, *step_path.split("/")), "{}\n")
    commit_all(repo, "step file")
    _git(repo, "update-ref", origin_ref, "HEAD")
    _git(repo, "checkout", "-q", "main")
    check("step_homed: scope, the step file is on no branch main checks out",
          not os.path.exists(os.path.join(repo, *step_path.split("/"))))
    resolved, reads = git_reads_during(lambda: rh.value_resolves(step_path, repo))
    verbs = [verb for verb, _ in reads]
    cat_inputs = [lines for verb, lines in reads if verb == "cat-file"]
    check("step_homed: resolves on the record branch ref", resolved is True, resolved)
    check("step_homed: no for-each-ref, so no all-refs batch", "for-each-ref" not in verbs, reads)
    check("step_homed: one cat-file of at most two refs", len(cat_inputs) == 1 and len(cat_inputs[0]) <= 2,
          reads)
    check("step_homed: the cat-file reads the record ref that record_refs gives for the default key",
          bool(cat_inputs) and (origin_ref + ":" + step_path) in cat_inputs[0], reads)


def case_step_path_fast_reads_the_record_branch_the_layout_key_names():
    """A repo whose layout extras key names a fork branch: a step path on that branch's origin ref is fast-read from
    that ref, from the repo root and from a folder under it. The default-key case above is the green control."""
    import ruled_store  # lint/ruled_store.py: the record branch refs (record_refs) and the step folder (STEP_DIR)
    repo = main_repo("case_fork_key_repo")
    write(os.path.join(repo, ".claude", "layout-extras.json"), json.dumps({"kinds": {}, "record-branch": "roadmap-fork"}))
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    step_path = ruled_store.STEP_DIR + "wheel-speed.json"
    fork_ref = ruled_store.record_refs(repo)[0][0]
    _git(repo, "checkout", "-q", "-b", "fork-work")
    write(os.path.join(repo, *step_path.split("/")), "{}\n")
    commit_all(repo, "step file")
    _git(repo, "update-ref", fork_ref, "HEAD")
    _git(repo, "checkout", "-q", "main")
    subfolder = os.path.join(repo, "sub")
    os.makedirs(subfolder, exist_ok=True)
    check("step_path fork: scope, the layout key names the fork ref", fork_ref == "refs/remotes/origin/roadmap-fork", fork_ref)
    check("step_path fork: scope, the step file is on no branch main checks out",
          not os.path.exists(os.path.join(repo, *step_path.split("/"))))
    for label, cwd in (("root", repo), ("subfolder", subfolder)):
        resolved, reads = git_reads_during(lambda cwd=cwd: rh.value_resolves(step_path, cwd))
        verbs = [verb for verb, _ in reads]
        cat_inputs = [lines for verb, lines in reads if verb == "cat-file"]
        check("step_path fork, %s: resolves on the fork ref" % label, resolved is True, resolved)
        check("step_path fork, %s: no for-each-ref, so no all-refs batch" % label, "for-each-ref" not in verbs, reads)
        check("step_path fork, %s: the one cat-file reads the step path on the fork ref" % label,
              len(cat_inputs) == 1 and (fork_ref + ":" + step_path) in cat_inputs[0], reads)


def case_default_branch_not_main_still_resolves():
    repo = make_repo("case_trunk_repo")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/trunk")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    refs = rh._list_refs(repo)
    check("trunk: scope, the repo's branch is trunk and it has no main",
          "refs/heads/trunk" in refs and "refs/heads/main" not in refs, refs)
    resolved, reads = git_reads_during(lambda: rh.value_resolves("x.md", repo))
    verbs = [verb for verb, _ in reads]
    check("trunk: a home on the default branch still resolves", resolved is True, resolved)
    check("trunk: takes the slow path, for-each-ref runs, since no fast ref names a branch here",
          "for-each-ref" in verbs, reads)


def case_failed_read_is_not_cached_as_missing():
    repo = main_repo("case_failed_read_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    state = {"injected": False}
    real_run_git = rh._run_git

    def fail_first_cat_file(cwd, args, input_text=None):
        if args and args[0] == "cat-file" and not state["injected"]:
            state["injected"] = True
            return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal: simulated read failure")
        return real_run_git(cwd, args, input_text=input_text)

    rh._run_git = fail_first_cat_file
    try:
        rh.value_resolves("x.md", repo)  # the first read fails; whatever it answers, it must not be kept
        check("failed_read: scope, the injected cat-file failure was reached", state["injected"], state)
        resolved = rh.value_resolves("x.md", repo)
    finally:
        rh._run_git = real_run_git
    check("failed_read: a later read of the same home answers from git, not from the failed read",
          resolved is True, resolved)


def case_failed_slow_read_is_not_cached_as_missing():
    """The twin of case_failed_read_is_not_cached_as_missing. That case fails the fast read, which never reaches the
    slow read's store. Here the value sits on a side branch only, so the fast read misses and the all-refs read fails:
    the failed read answers False for its value and stores nothing, so the next read answers from git."""
    repo = main_repo("case_failed_slow_read_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)
    _git(repo, "checkout", "-q", "-b", "side-slow")
    write(os.path.join(repo, "only-here.md"), "side\n")
    commit_all(repo, "side only")
    _git(repo, "checkout", "-q", "main")
    state = {"listed": False, "injected": False}
    real_run_git = rh._run_git

    def fail_first_all_refs_read(cwd, args, input_text=None, timeout=None):
        if args and args[0] == "for-each-ref":
            state["listed"] = True
        if args and args[0] == "cat-file" and state["listed"] and not state["injected"]:
            state["injected"] = True
            return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal: simulated read failure")
        return real_run_git(cwd, args, input_text=input_text, timeout=timeout)

    rh._run_git = fail_first_all_refs_read
    try:
        first = rh.value_resolves("only-here.md", repo)
        check("failed_slow_read: scope, the injected all-refs cat-file failure was reached", state["injected"], state)
        check("failed_slow_read: the failed all-refs read answers False for its value", first is False, first)
        resolved = rh.value_resolves("only-here.md", repo)
    finally:
        rh._run_git = real_run_git
    check("failed_slow_read: a later read of the same home answers from git, not from the failed read",
          resolved is True, resolved)


def case_slow_read_limit_grows_with_misses_then_caps():
    """The all-refs read's limit is GIT_TIMEOUT per missed value, capped at SLOW_BATCH_TIMEOUT_CAP (resolve_values).
    One missed value keeps the default limit. Each count is its own repo, so no memo answer carries over."""
    for misses, want in ((1, 10), (2, 20), (3, 30), (4, 30)):
        repo = main_repo("case_slow_limit_%d_repo" % misses)
        write(os.path.join(repo, "x.md"), "hello\n")
        commit_all(repo)
        side = "side-limit-%d" % misses
        _git(repo, "checkout", "-q", "-b", side)
        values = ["limit-%d-%d.md" % (misses, i) for i in range(misses)]
        for value in values:
            write(os.path.join(repo, value), "side\n")
        commit_all(repo, "side only")
        _git(repo, "checkout", "-q", "main")
        resolved, calls = git_calls_during(lambda: rh.resolve_values(values, repo))
        reads = all_refs_reads(calls)
        check("slow_limit %d: scope, one all-refs cat-file names the side branch's ref" % misses,
              len(reads) == 1 and any(ln.startswith("refs/heads/%s:" % side) for ln in reads[0][0]), calls)
        check("slow_limit %d: the all-refs cat-file's limit is %d" % (misses, want),
              [limit for _, limit in reads] == [want], [limit for _, limit in reads])
        check("slow_limit %d: every value resolves on the side branch" % misses,
              len(resolved) == misses and all(resolved.values()), resolved)


# --------------------------------------------------------------------------- main(), end to end

def _run_main(hook_payload, env=None, timeout=30):
    return subprocess.run(
        [sys.executable, MODULE_PATH],
        input=json.dumps(hook_payload), capture_output=True, text=True, timeout=timeout, env=env,
    )


def _blocks(result):
    """True when main()'s stdout is a block decision. The known-bad half of every silent pair."""
    try:
        return json.loads(result.stdout.strip()).get("decision") == "block"
    except Exception:
        return False


def case_main_silent_no_memory_folder():
    session_dir = os.path.join(ROOT, "case_main_silent")
    os.makedirs(session_dir, exist_ok=True)
    records = [human_record("hi", T0)]
    path = write_transcript(session_dir, records)
    result = _run_main({"transcript_path": path, "cwd": ROOT})
    check("main_silent: exit 0", result.returncode == 0, result.returncode)
    check("main_silent: nothing printed", result.stdout.strip() == "", result.stdout)
    # KNOWN-BAD PAIR: silence proves nothing from a hook that is silent for every input. The same
    # transcript with a memory folder holding a note with no home line must block.
    memory_dir = os.path.join(session_dir, "memory")
    os.makedirs(memory_dir, exist_ok=True)
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nNo home line.\n")
    bad = write_transcript(session_dir, [human_record("hi", T0),
                                         assistant_record(tool_use=write_tool_use(mem_path))])
    paired = _run_main({"transcript_path": bad, "cwd": ROOT})
    check("main_silent: known-bad pair blocks", _blocks(paired), paired.stdout)


def case_main_blocks():
    session_dir, memory_dir = new_session("case_main_blocks")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nNo home line.\n")
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    result = _run_main({"transcript_path": path, "cwd": ROOT})
    check("main_blocks: exit 0", result.returncode == 0, result.returncode)
    try:
        payload = json.loads(result.stdout.strip())
    except Exception:
        payload = None
    check("main_blocks: prints a block decision", (payload or {}).get("decision") == "block", result.stdout)
    check("main_blocks: reason names the file", "notes.md" in (payload or {}).get("reason", ""), result.stdout)


# ---------------------------------------------------------------------------
# A missing git binary stands the whole hook down, silently, even though the memory file
# would otherwise resolve fine if git worked.

def case_main_missing_git_binary_stands_down():
    repo = make_repo("case_main_missing_git_repo")
    write(os.path.join(repo, "x.md"), "hello\n")
    commit_all(repo)

    session_dir, memory_dir = new_session("case_main_missing_git")
    mem_path = os.path.join(memory_dir, "notes.md")
    # An UNRESOLVED home, so that only a working git makes the hook speak. A home that resolves
    # reads silent with or without git, and the stand-down would prove nothing.
    write(mem_path, "# Note\n\nhome: no/such/file.md\n")
    records = [
        human_record("do the thing", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    control = _run_main({"transcript_path": path, "cwd": repo})
    check("main_missing_git: known-bad pair blocks with git present", _blocks(control), control.stdout)

    empty_path_dir = os.path.join(ROOT, "empty_path_for_git_test")
    os.makedirs(empty_path_dir, exist_ok=True)
    env = dict(os.environ)
    env["PATH"] = empty_path_dir
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = _run_main({"transcript_path": path, "cwd": repo}, env=env)
    check("main_missing_git: exit 0", result.returncode == 0, result.returncode)
    check("main_missing_git: nothing printed", result.stdout.strip() == "", result.stdout)


# ---------------------------------------------------------------------------
# A repo git itself cannot read -- a `.git` file pointing at a missing gitdir -- stands the
# hook down silently, even with a correct-looking home: value in the memory file.

def case_main_repo_git_cannot_read_stands_down():
    broken = os.path.join(ROOT, "broken_git_repo")
    os.makedirs(broken, exist_ok=True)
    write(os.path.join(broken, ".git"), "gitdir: /this/does/not/exist\n")

    session_dir, memory_dir = new_session("case_broken_git")
    mem_path = os.path.join(memory_dir, "notes.md")
    write(mem_path, "# Note\n\nhome: some/plausible/path.md\n")
    records = [
        human_record("file it", T0),
        assistant_record(tool_use=write_tool_use(mem_path)),
    ]
    path = write_transcript(session_dir, records)
    result = _run_main({"transcript_path": path, "cwd": broken})
    check("main_broken_git_repo: exit 0", result.returncode == 0, result.returncode)
    check("main_broken_git_repo: nothing printed", result.stdout.strip() == "", result.stdout)
    sound = make_repo("case_broken_git_control_repo")
    write(os.path.join(sound, "x.md"), "hello\n")
    commit_all(sound)
    control = _run_main({"transcript_path": path, "cwd": sound})
    check("main_broken_git_repo: known-bad pair blocks in a readable repo", _blocks(control),
          control.stdout)


def main():
    case_a_no_home_line()
    case_b_process_only_passes()
    case_c_ref_vs_uncommitted()
    case_d_peer_fresh_write_no_tool_use_silent()
    case_e_memory_md_ignored()
    case_f_no_memory_folder()
    case_g_stop_hook_active()
    case_h_two_sections_one_missing()
    case_idle_turn_never_parses_the_whole_transcript()
    case_bash_names_specific_file()
    case_bash_names_folder_only()
    case_bash_read_only_old_files_silent()
    case_bash_names_folder_tilde_and_home_forms()
    case_bash_whole_component_not_substring()
    case_values_that_are_no_home()
    case_fence_hides_fake_content()
    case_home_only_inside_fence_blocks()
    case_frontmatter_home_passes()
    case_wrapped_value_and_remedy_wording()
    case_git_failure_for_one_value_keeps_other_findings()
    case_deleted_path_and_unpushed_branch()
    case_batch_check_single_process_call()
    case_unreadable_file_skipped_others_still_reported()
    case_batch_check_missing_echo_not_mistaken_for_blob()
    case_value_on_main_skips_the_all_refs_batch()
    case_value_only_on_side_branch_still_resolves()
    case_missing_value_still_false()
    case_step_homed_value_skips_the_all_refs_batch()
    case_step_path_fast_reads_the_record_branch_the_layout_key_names()
    case_default_branch_not_main_still_resolves()
    case_failed_read_is_not_cached_as_missing()
    case_failed_slow_read_is_not_cached_as_missing()
    case_slow_read_limit_grows_with_misses_then_caps()
    case_main_silent_no_memory_folder()
    case_main_blocks()
    case_main_missing_git_binary_stands_down()
    case_main_repo_git_cannot_read_stands_down()

    if FAILED:
        print("test_ruling_home FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print("test_ruling_home PASS: all checks right")
    return 0


if __name__ == "__main__":
    sys.exit(main())
