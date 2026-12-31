"""The facts file of a compaction audit (decision precompact-handoff): what is true now for each thing the handoff
names, one line each. `--audit-brief` writes it inside its own process. A read that fails says UNKNOWN, never a state.

    PR #N: draft, head <sha> | PR #N: ready, head <sha> | PR #N: not open[, merged|closed] | PR #N: UNKNOWN
    card N: open|answered, <export commit time> | card N: UNKNOWN
    job <id>: running | jobs: UNKNOWN (with `opened PRs: UNKNOWN`: the transcript was not read)
    branch <name>: head <sha> | branch <name>: UNKNOWN
"""
import importlib
import json
import os
import re
import sys
import threading

LIST_PAGE = 100  # one page of the open-PR list; a full page may leave an open PR out
# `owner/repo#N` and a pull request URL: the forms the handoff names another repository's PR in. A bare `#N` is this repo's.
_OTHER_PR = re.compile(r"(?<![\w./-])(?:(?:https?://)?github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:#|/pull/)(\d{1,6})\b")
# A page item: `page:N`, `card N`, `item N` with their comma lists, and a list after a colon (`page items, open: N, N`).
# Three digits or more, so "items 4 and 5" of a plan are no cards.
_CARD = re.compile(r"\b(?:page:|(?:cards?|items?)[ \t]+)(\d{3,5}\b(?:[ \t]*(?:,|and)[ \t]*\d{3,5}\b)*)", re.I)
_CARD_LIST = re.compile(r"\b(?:cards|page items)\b[^\n:]{0,80}:[ \t]*(\d{3,5}\b(?:[ \t]*,[ \t]*\d{3,5}\b)*)", re.I)
# A named branch: backticked after the word "branch", or any name under lane/, claude/ or archive/.
_BRANCH = re.compile(r"\bbranch(?:es)?[ \t]+`([^`\s]+)`|(?<![\w./-])(?:origin/)?((?:lane|claude|archive)/[\w./-]*\w)", re.I)
_FIELD = re.compile(r'^[^:]+:([^:]+):  "(n|item|status|act|followup)": (.*?),?$')


def _warn(what, error):
    sys.stderr.write("handoff_facts: could not read %s: %s\n" % (what, error))


def card_numbers(text):
    found = [n for rx in (_CARD, _CARD_LIST) for m in rx.finditer(text) for n in re.findall(r"\d+", m.group(1))]
    return sorted({int(n) for n in found})


def branch_names(text):
    found = [(m.group(1) or m.group(2)) for m in _BRANCH.finditer(text)]
    found = [name[len("origin/"):] if name.startswith("origin/") else name for name in found]
    return [n for n in dict.fromkeys(found) if not n.startswith("-") and ".." not in n and not set(n) & set("*?[")]


def _session_work(transcript):
    """(running job ids, [(PR number, repo or None)] the session opened), or None when the transcript cannot be read."""
    try:
        stall = importlib.import_module("stall_watch")  # by name: the guard's import graph never runs stall_watch
        prs = stall.OpenedPRs()
        jobs = stall.scan_jobs(transcript, prs=prs)[0]
        return list(jobs), [(int(number), repo) for (number, _), repo in prs.made.items()]
    except Exception:
        return None  # the file says it: `jobs: UNKNOWN`


def _read_prs(numbers, repo, cwd, hung):
    """{number: the text after `PR #N: `} for one repo (None: the checkout's). With more than one number, one read of
    the open-PR list answers each open one; each other number gets one read of its own, by the one PR reader
    (reread_check._read_group), at most PROOF_MAX_IDS. A number past that cap is `not open` only when the list was
    whole."""
    import ci_wake
    import git_reads
    reread = importlib.import_module("reread_check")
    listed, whole = {}, False
    if len(numbers) > 1:
        try:
            pulls = ci_wake.open_pulls(repo, cwd, LIST_PAGE, git_reads.silence_window())
            listed = {p["number"]: {"sha": p["headRefOid"], "draft": p["isDraft"]} for p in pulls}
            whole = len(pulls) < LIST_PAGE
        except Exception as e:
            _warn("the open pull requests", e)
            if isinstance(e, ci_wake.Hung):
                hung.set()
    rest = sorted((n for n in numbers if n not in listed), reverse=True)  # the newest first, under the cap
    cache = {}
    states = reread._read_group(rest, cwd, reread.PROOF_MAX_IDS, repo, hung, cache)
    out = {}
    for n in numbers:
        state = "OPEN" if n in listed else states.get(n)
        if state == "OPEN":
            head = listed.get(n) or cache.get(str(n), {})
            out[n] = "%s, head %s" % ("draft" if head.get("draft") else "ready", head.get("sha"))
        elif state in ("MERGED", "CLOSED"):
            out[n] = "not open, %s" % state.lower()
        elif state == "NOTPR" or (whole and n in rest[reread.PROOF_MAX_IDS:]):
            out[n] = "not open"
        else:
            out[n] = "UNKNOWN"
    return out


def pr_lines(numbers, text, opened, own, cwd):
    """The PR lines: the bare `#N` numbers of the handoff, its `owner/repo#N` names, and the PRs the session opened.
    A line names its repo when the handoff does, or when two repos' PRs of one number differ."""
    mine = "%s/%s" % own if own else ""
    wanted = {None: dict.fromkeys(numbers)}  # repo -> {number: True when the line names the repo}
    named = [(repo, int(n), True) for repo, n in _OTHER_PR.findall(text)]
    for repo, number, with_repo in named + [(repo, n, False) for n, repo in opened]:
        repo = None if repo and repo.lower() == mine.lower() else repo
        group = wanted.setdefault(repo, {})
        group[number] = bool(repo) and (with_repo or bool(group.get(number)))
    hung = threading.Event()
    lines, bare = [], {}
    for repo, group in wanted.items():
        found = _read_prs(list(group), repo, cwd, hung) if group else {}
        for number, said in found.items():
            if not group[number] and number not in bare:
                bare[number] = said
                lines.append("PR #%d: %s" % (number, said))
            elif group[number] or bare[number] != said:
                lines.append("PR %s#%d: %s" % (repo or "", number, said))
    return lines


def card_lines(numbers, cwd):
    """The card lines, from the record branch as one fetch brings it: one `git grep` over the waiting copy's items and
    answers, and one `git log` for the export commit's time. A failed fetch reads UNKNOWN, never an older copy. A card
    is answered when its item is closed or holds an answer other than a park or a follow-up."""
    if not numbers:
        return []
    unknown = ["card %d: UNKNOWN" % n for n in numbers]
    try:
        import git_reads
        from guard_core import layout_module
        from local_time import repo_root
        root = repo_root(cwd)
        if not root:
            return unknown
        branch, folder = importlib.import_module("feedback_guard").waiting_copy(layout_module(), root)
        ref = "refs/remotes/origin/" + branch
        if not git_reads.fetch_remote(root, "origin", branches=("+refs/heads/%s:%s" % (branch, ref),)):
            return unknown
        grep = git_reads._git(root, "grep", "--no-color", "--no-line-number", "--no-column", "-E",
                              "-e", '^  "(n|item|status|act|followup)": ', ref, "--",
                              folder + "/items", folder + "/answers")
        log = git_reads._git(root, "log", "-1", "--format=%cI", ref, "--", folder)
        if grep is None or grep.returncode != 0 or log is None or log.returncode != 0 or not log.stdout.strip():
            return unknown
        docs = {}
        for line in grep.stdout.splitlines():
            found = _FIELD.match(line)
            if found:
                docs.setdefault(found.group(1), {})[found.group(2)] = json.loads(found.group(3))
        items, answered = {}, set()
        for path, data in docs.items():
            folder_name, name = path.split("/")[-2:]
            stem = os.path.splitext(name)[0]
            if folder_name == "items":
                items[data.get("n")] = (stem, data.get("status") == "closed")
            elif data.get("act") != "park" and data.get("followup") is not True:
                answered.add(data.get("item") or stem)
        when = log.stdout.strip()
        return ["card %d: %s, %s" % (n, "answered" if items[n][1] or items[n][0] in answered else "open", when)
                if n in items else "card %d: UNKNOWN" % n for n in numbers]
    except Exception as e:
        _warn("the record branch", e)
        return unknown


def branch_lines(names, cwd):
    """The branch lines, from one `git ls-remote` for all the names."""
    if not names:
        return []
    heads = None
    try:
        import git_reads
        heads = git_reads.ls_remote_branches(cwd, "origin", names)
    except Exception as e:
        _warn("the branch heads", e)
    return ["branch %s: %s" % (n, "head " + heads[n] if heads and n in heads else "UNKNOWN") for n in names]


def write_facts(path, text, numbers, transcript, own, cwd):
    """Writes the facts file of the handoff `text` to `path`, whole or not at all. `numbers` are the handoff's bare `#N`
    ids, `own` this checkout's (owner, repo) or None. True when it was written. Never raises."""
    try:
        work = _session_work(transcript)
        lines = []
        for read, what in ((lambda: pr_lines(numbers, text, work[1] if work else [], own, cwd)
                            + ([] if work else ["opened PRs: UNKNOWN"]), "PRs"),
                           (lambda: card_lines(card_numbers(text), cwd), "cards"),
                           (lambda: ["job %s: running" % j for j in work[0]] if work else ["jobs: UNKNOWN"], "jobs"),
                           (lambda: branch_lines(branch_names(text), cwd), "branches")):
            try:
                lines += read()
            except Exception as e:
                _warn(what, e)
                lines.append("%s: UNKNOWN" % what)
        import file_lock
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", errors="replace") as f:
            f.write("".join(line + "\n" for line in lines))
        file_lock.replace_file(tmp, path)
        return True
    except Exception as e:
        _warn("the facts", e)
        return False
