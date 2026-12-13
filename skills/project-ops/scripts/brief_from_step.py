#!/usr/bin/env python3
"""Prints a lane brief for one roadmap step, filled into templates/brief.md. Standard library only.

    python3 brief_from_step.py SLUG [--repo DIR] [--ref REF] [--topic SLUG] [--cap N]
        [--role R] [--files PATH...] [--round N] [--prior-work TEXT] [--transcript F] [--json]

The step is roadmap/data/steps/SLUG.json at REF in DIR (default: the current folder at origin/roadmap). The rulings
are the store's entries (lint/ruled_store.py) whose step is SLUG, open or closed, plus each entry whose id or alias the
step note names. Each ruling prints with its id, its time, its source and its plain statement (`ruling`), cut at a sentence
end near 200 characters and its source cut at a clause end near 80, and `[cut]` at the part cut,
then one line that gives the place of each whole text (`origin/roadmap:roadmap/rulings/<id>.json`).
`[cut]` stands at the part that was cut: after the statement, or after the source inside the brackets.
The store has no field that marks a grant: a ruling whose id, statement or `quote` names a grant or permission (grant,
permit, permission, allow, approve, exception, go ahead) prints `[grant]`, its statement whole, then the store's `quote` (his exact
words) as `His words: "..."` when the quote has a word of three or more letters the statement lacks, with its source whole. The tool prints no other `quote`.

A step file has no field for files or a topic, and an optional `done_check` (text) and `ci_only` (true). The tool prints
a marker for each one missing, for the coordinator to fill, and invents nothing; `ci_only` adds `proved at batch CI`. Under Files it lists only the paths the step note names; it copies no other note text.
An absent or unreadable store prints `Rulings: unknown (store ...)`, never "no rulings".

`--role lane` (the default) prints the lane brief above. `--role builder|test-author|reviewer|fix-verifier|plan|explore`
prints that agent's brief instead: the `## ` headings are BRIEF_FIELDS (hooks/shared_names.py), their bodies the matching
sections of the same template, and the lane-only lines stay out. An explore brief has Task, Files, Rulings and Report cap
only; a plan brief adds the premise form (decision premise-format). A template line that starts `[lane] `, `[agent] ` or
`[plan] ` prints, tag cut off, only in that kind of brief. A brief's first line is the marker the role needs (`Round N of 3`
from `--round N` for a builder or reviewer when N is 2 or 3, `Fix check` for a fix verifier, `Guard or check: yes` when a
`--files` path is a guard module). A fix verifier's brief also has a `Guard or check:` line (yes for a guard module, else a
placeholder for the coordinator) and a finding line after its marker. `--files` lists the paths under Files and puts the suites `mutate_guard.py --tests-for` names
for each under Done-check. `--prior-work` fills the Prior work line; `--transcript F` is the session transcript the guard
reads to back a `none found for ...` there, so a none with no search in it exits 3. `--json` prints {prompt, subagent_type, model,
effort}, the model and effort from the round rows and the role rows of decision agent-model-cap. The brief is judged by
guard.spawn_brief_hits before it prints. A printed brief passes the guard only when `--transcript` is given: without it the
guard cannot read a `none found` Prior work line and does not refuse it. `--role refuter` prints
nothing: its brief is the task and the plan word for word (decision plan-refuter).

Exit 0 with the brief on stdout; exit 1 when the step file is missing or unreadable; exit 2 on a bad argument; exit 3
when the guard's brief checks refuse the brief (the rule and its reason on stderr).
Cost: four git reads: the two of ruled_store.read_store, one more ls-tree of the ruling folder to count unreadable
files, and one cat-file --batch for the step. A role brief with `--files` also runs `mutate_guard.py --tests-for` once per
path, a subprocess each. No file is written.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", "..", "lint"))
import ruled_store  # noqa: E402  the one reader of the ruled store

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.append(os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402  the one home for starting a child process with no console window
from guard_core import PRIOR_WORK_EXEMPT_ROLES  # noqa: E402  the one list of roles that name no prior work
from shared_names import BRIEF_FIELDS, FIX_CHECK_MARKER, REVIEW_GUARD_MARKER  # noqa: E402  glossary-ok: the name is the code's own; the rename to fix verifier is not built

TEMPLATE = os.path.join(HERE, "..", "templates", "brief.md")  # the one template
FILES_MARKER = "<coordinator names the files>"
CHECK_MARKER = "<coordinator names the check that proves done>"
TOPIC_MARKER = "<topic-slug>"
PROVED = "proved at batch CI"  # the Done-check form for a check only batch CI can prove
# A template line that starts with one of these tags prints, tag cut off, only in the brief it names: `ci_only` when the
# step sets ci_only, `lane` in the lane brief, `agent` in each role brief, `plan` in the plan's brief.
LINE_TAG = re.compile(r"\[(ci_only|lane|agent|plan)\] ")
# A file name in step-note text; the same shape the test reads as "a path".
PATH = re.compile(r"[\w./~-]+\.(?:py|md|json|sh|mjs|js|yml|yaml|html|txt|tmpl)\b")
# A ruling's id, plain statement or quote that names a grant or permission; a false hit only costs length, a miss drops
# the words that set a grant's limit.
GRANT = re.compile(r"\b(?:grant\w*|permit\w*|permission\w*|allow\w*|approv\w*|exception\w*|go[\s-]+ahead)\b", re.I)
QUOTE_MARKS = "\"\u201c\u201d"  # a stored quote may hold its own quotation marks
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")
CLAUSE_END = re.compile(r"[;,.:](?=\s|$)|(?=\s\()")  # a clause ends at punctuation, or before a parenthesis
CUT_NEAR = 200  # a ruling's plain statement longer than this is cut at a sentence end near it
CUT_MARK = "[cut]"
SOURCE_NEAR = 80  # the same for a non-grant ruling's source, at a clause end
FENCE = re.compile(r"```.*?(?:```|\Z)", re.S)
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


class NoStep(Exception):
    """The step file is missing or is not a JSON object."""


def read_step(slug, repo, ref):
    if not ruled_store.STEP_SLUG.match(slug):
        raise NoStep("not a step slug: %s" % slug)
    spec = "%s:%s%s.json" % (ref, ruled_store.STEP_DIR, slug)
    blob = ruled_store._batch_blobs(repo, [spec]).get(spec)
    if blob is None:
        raise NoStep("no step file for %s at %s" % (slug, ref))
    try:
        step = json.loads(blob.decode("utf-8"))
    except ValueError:
        step = None
    if not isinstance(step, dict):
        raise NoStep("the step file for %s is not a JSON object" % slug)
    return step


def _names(entry):
    aliases = entry.get("aliases")
    listed = [a for a in aliases if isinstance(a, str)] if isinstance(aliases, list) else []
    return [n for n in [entry.get("id")] + listed if isinstance(n, str) and n]


def governing(entries, slug, note):
    """The entries for this step: its slug among the entry's steps, or an id or alias the note names as a whole word.
    The match ignores case, since notes write store id `r9` as "R9"."""
    def named(name):
        return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(name), note, re.IGNORECASE) is not None
    return [e for e in entries if slug in ruled_store.steps_of(e) or any(named(n) for n in _names(e))]


def is_grant(entry):
    """The store has no field that marks a grant, so the entry's id, its plain statement or its quote names one."""
    quote = entry.get("quote")
    return GRANT.search("%s %s %s" % (entry.get("id", ""), entry.get("ruling", ""),
                                     quote if isinstance(quote, str) else "")) is not None


def cut_near(text, near, end_re):
    """`text` whole when it is at most `near` long; else cut at the last match of `end_re` between near/2 and `near`,
    or at the first one after `near` when it ends by 1.5 * near, else at the last space before `near`. The second value
    says whether it cut: a match at the text's own end cuts nothing."""
    if len(text) <= near:
        return text, False
    ends = [m.start() if m.end() == m.start() else m.end() for m in end_re.finditer(text)]
    before = [e for e in ends if near // 2 <= e <= near]
    after = [e for e in ends if near < e <= near * 3 // 2]
    cut = before[-1] if before else after[0] if after else len(text[:near].rsplit(" ", 1)[0])
    if cut >= len(text.rstrip()):
        return text, False
    return text[:cut].rstrip().rstrip(",;:"), True


def his_words(statement, quote):
    """` His words: "<quote>"` when the quote has a word of three or more letters the statement lacks, else nothing. A quote that already holds a
    quotation mark prints as stored, so its marks are not doubled."""
    if not isinstance(quote, str) or not quote.strip():
        return ""
    quote = " ".join(quote.split())
    held_words = set(re.findall(r"\w+", statement.lower()))
    if all(w in held_words for w in re.findall(r"[^\W\d_]{3,}", quote.lower())):
        return ""  # a bare pick label ("c", "1016 a") adds nothing the statement lacks
    held = any(c in QUOTE_MARKS for c in quote)
    return " His words: %s" % (quote if held else '"%s"' % quote)


def ruling_line(entry):
    """The ruling's line and whether it was cut. A grant prints its plain statement whole, then his exact words (`quote`)
    when they add a word of three or more letters the statement lacks, since they set its limit, with its source whole. Any other ruling prints
    its plain statement cut near CUT_NEAR characters and its source cut near SOURCE_NEAR, who and how only, and `[cut]`
    after each part that was cut."""
    at = entry.get("at", "?")
    mark = " [closed]" if entry.get("status") == "closed" else ""
    rid = entry.get("id", "?")
    statement = " ".join(str(entry.get("ruling", "")).split())
    source = " ".join(str(entry.get("source", "?")).split())
    quote = entry.get("quote")
    if is_grant(entry):
        return "- %s%s [grant]: %s%s (%s, %s)" % (rid, mark, statement, his_words(statement, quote), at, source), False
    text, cut_text = cut_near(statement, CUT_NEAR, SENTENCE_END)
    short, cut_source = cut_near(source, SOURCE_NEAR, CLAUSE_END)
    return "- %s%s: %s%s (%s, %s%s)" % (rid, mark, text, " " + CUT_MARK if cut_text else "", at, short,
                                        " " + CUT_MARK if cut_source else ""), cut_text or cut_source


def unreadable_files(repo, ref, read):
    """How many ruling files the folder lists that read_store did not return: read_store skips a file that is not a
    JSON object, so the folder's names less the entries read is the count."""
    code, listing = ruled_store._git(repo, ["ls-tree", "-z", "--name-only", ref, ruled_store.STORE_DIR])
    names = [n for n in listing.split(b"\0") if n.endswith(b".json")] if code == 0 else []
    return max(len(names) - read, 0)


def rulings_block(slug, step, repo, ref):
    entries, state = ruled_store.read_store(repo, ref)
    if state != "ok":
        return "Rulings: unknown (store %s)" % state
    lines = []
    bad = unreadable_files(repo, ref, len(entries))
    if bad:
        lines.append("Rulings: unknown (%d unreadable ruling file%s)" % (bad, "" if bad == 1 else "s"))
    found = governing(entries, slug, str(step.get("note") or ""))
    printed = [ruling_line(e) for e in found]
    lines += [line for line, _ in printed]
    if any(cut for _, cut in printed):
        lines.append("%s: the whole text is %s:%s<id>.json." % (CUT_MARK, ruled_store.STORE_REF, ruled_store.STORE_DIR))
    return "\n".join(lines) if lines else "None names this step in the store."


def files_block(step):
    named = []
    for path in PATH.findall(FENCE.sub("", str(step.get("note") or ""))):
        if path not in named:
            named.append(path)
    head = ["Named in the step note: %s" % ", ".join(named)] if named else []
    return "\n".join(head + [FILES_MARKER])


def check_line(step):
    """The Done-check line from the step's optional `done_check` text and `ci_only` flag. The note is never read."""
    given = step.get("done_check")
    line = given.strip() if isinstance(given, str) and given.strip() else CHECK_MARKER
    return line + " (%s)" % PROVED if step.get("ci_only") is True else line


def step_values(slug, step, repo, ref, topic, cap):
    """The template's placeholder values for one step."""
    text = lambda key: str(step.get(key) or "").strip()  # noqa: E731
    return {
        "slug": slug, "topic": topic or text("topic") or TOPIC_MARKER, "title": text("title"), "why": text("why"),
        "source": text("source") or "unknown", "files": files_block(step), "rulings": rulings_block(slug, step, repo, ref),
        "check": check_line(step),
        "cap": "" if cap is None else " (at most %d lines)" % cap,  # no cap given: the brief names no size
    }


def fill(template, values, step, kind="lane"):
    """`template` with its tagged lines chosen and its placeholders filled. `kind` is the brief's kind: lane, agent or
    plan. One pass, so a quote that holds `{{x}}` is never filled again."""
    shown = {"ci_only": step.get("ci_only") is True and kind == "lane",  # the batch-CI rule is the lane's own line
             "lane": kind == "lane", "agent": kind != "lane", "plan": kind == "plan"}
    lines = []
    for line in template.split("\n"):
        tag = LINE_TAG.match(line)
        if tag is None:
            lines.append(line)
        elif shown[tag.group(1)]:
            lines.append(line[tag.end():])
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), "\n".join(lines))


def read_template():
    with open(TEMPLATE, encoding="utf-8") as f:
        return f.read()


def build(slug, repo=".", ref=ruled_store.STORE_REF, topic=None, cap=None):
    """The brief text for step `slug`. Raises NoStep when the step file cannot be read."""
    step = read_step(slug, repo, ref)
    return fill(read_template(), step_values(slug, step, repo, ref, topic, cap), step)


# The brief of one agent role. Each body is the template's own section; a role keeps the first paragraph of Done-check,
# where the rest is the lane's own process.
ROLE_AGENT = {"builder": "builder", "test-author": "test-author", "reviewer": "reviewer", "fix-verifier": "reviewer",
              "plan": "Plan", "explore": "Explore"}
ROUND_ROLES = ("builder", "reviewer")  # a brief for these may open with `Round N of 3`
EXPLORE_FIELDS = ("Task", "Files", "Rulings", "Report cap")  # a read-only search has no failure classes or done check
EXPLORE_DROPS = ("Fences:", "For test or merge changes")  # Task lines of a role that changes nothing
GRANT_PREFIX = "Grant:"  # a line of the step's Why that grants the lane something; a role's brief never carries it
GUARD_LINE_UNKNOWN = "Guard or check: <coordinator names yes or no>"  # a fix verifier's line when no --files path is a guard module
FINDING_LINE = "Finding: <coordinator names the finding the fix answers>"
ROLE_TASK_LINE = {  # the line a role's Task adds, for the coordinator to fill
    "test-author": "Old sha for the red run: <coordinator names the base commit>",
    "reviewer": "PR and head: <coordinator names the pull request and its head sha>",
    "fix-verifier": "PR and head: <coordinator names the pull request and its head sha>",
}
PRIOR_WORK_PREFIX = "Prior work:"


class BriefRefused(Exception):
    """The guard's brief checks refuse the printed brief. Carries the rule and its reason."""


def template_sections():
    """{heading: body} of the template's `## ` sections, each body without its heading line and its blank edges."""
    sections, name, body = {}, None, []
    for line in read_template().split("\n"):
        if line.startswith("## "):
            if name is not None:
                sections[name] = "\n".join(body).strip("\n")
            name, body = line[3:].strip(), []
        elif name is not None:
            body.append(line)
    if name is not None:
        sections[name] = "\n".join(body).strip("\n")
    missing = [f for f in BRIEF_FIELDS if f not in sections]
    if missing:
        raise NoStep("templates/brief.md has no section for %s" % ", ".join(missing))
    return sections


def guard_module_files(files):
    """The `--files` paths that are a guard module: a row of mutate_guard.GUARD_MODULE_FAMILIES, the one home of them."""
    import mutate_guard
    return [f for f in files if os.path.normpath(f).replace(os.sep, "/") in mutate_guard.GUARD_MODULE_FAMILIES]


def suites_for(files):
    """The sorted suites `mutate_guard.py --tests-for` names for the `--files` paths, each once. A run that fails adds
    `unknown (...)` for that path, never a silent gap."""
    suites, unknown = set(), []
    for path in files:
        # No timeout here: each caller bounds the run (the printer's test runs the CLI with timeout=60; an agent's
        # shell tool has its own cut-off), and a pinned number would only guess at the machine's speed.
        done = _nowindow.run([sys.executable, os.path.join(ROOT, "hooks", "mutate_guard.py"), "--tests-for", path],
                             capture_output=True, text=True, cwd=ROOT)
        lines = [l.strip() for l in done.stdout.splitlines() if l.strip()]
        if done.returncode != 0 or any(l.startswith("ERROR") for l in lines):
            unknown.append("unknown (suites for %s)" % path)
        else:
            suites.update(lines)
    return sorted(suites) + unknown


def role_markers(role, rnd, files):
    """The lines a role's brief opens with, in order: its round or fix-check marker, then the guard marker. A fix
    verifier's brief always has a `Guard or check:` line (yes for a guard module, else a placeholder for the coordinator) and a finding
    line, so the verifier knows what it checks."""
    guard = guard_module_files(files)
    lines = []
    if role == "fix-verifier":
        lines.append(FIX_CHECK_MARKER)  # glossary-ok: the name is the code's own; the rename to fix verifier is not built
        # Only a guard module row proves `yes`; no row proves nothing about `no`, so the coordinator names it.
        lines.append(REVIEW_GUARD_MARKER if guard else GUARD_LINE_UNKNOWN)
        lines.append(FINDING_LINE)
        return lines
    if role in ROUND_ROLES and rnd > 1:
        lines.append("Round %d of 3" % rnd)
    if guard:
        lines.append(REVIEW_GUARD_MARKER)
    return lines


def role_task(body, role, prior_work):
    """The Task body for a role: the Prior work line filled from `prior_work`, else kept as the template's placeholder for
    a role the guard judges (every role but PRIOR_WORK_EXEMPT_ROLES; the guard refuses it, so the printer names the missing search), else left out; and the role's own line."""
    out = []
    for line in body.split("\n"):
        if role == "explore" and line.startswith(EXPLORE_DROPS):
            continue
        if not line.startswith(PRIOR_WORK_PREFIX):
            out.append(line)
        elif prior_work:
            out.append("%s %s" % (PRIOR_WORK_PREFIX, prior_work))
        elif ROLE_AGENT[role].lower() not in PRIOR_WORK_EXEMPT_ROLES:
            out.append(line)
    if role in ROLE_TASK_LINE:
        out.append(ROLE_TASK_LINE[role])
    return "\n".join(out)


def role_files(step_files, files):
    """The Files body: each `--files` path on its own line, in place of the coordinator's marker."""
    if not files:
        return step_files
    return "\n".join(["- %s" % f for f in files] + [l for l in step_files.split("\n") if l != FILES_MARKER])


def role_done_check(check, files):
    """The Done-check body: the check, and the suites `--tests-for` names for the files."""
    if not files:
        return check
    return "%s\nSuites for the files (`mutate_guard.py --tests-for`): %s" % (check, ", ".join(suites_for(files)) or "none")


def role_brief(slug, role, repo=".", ref=ruled_store.STORE_REF, topic=None, cap=None, files=(), rnd=1, prior_work=None):
    """The brief text for one agent role on step `slug`. Raises NoStep for a missing step."""
    step = read_step(slug, repo, ref)
    values = step_values(slug, step, repo, ref, topic, cap)
    # The lane's grant line is the lane's own; a role's brief drops it from the step's Why.
    values["why"] = "\n".join(l for l in values["why"].split("\n") if not l.lstrip().startswith(GRANT_PREFIX))
    sections = template_sections()
    files = list(files)
    kind = "plan" if role == "plan" else "agent"
    first = lambda name: fill(sections[name].split("\n\n")[0], values, step, kind)  # noqa: E731  a role keeps a section's first paragraph
    bodies = {
        "Task": role_task(fill(sections["Task"], values, step, kind), role, prior_work),
        "Files": role_files(values["files"], files),
        "Rulings": values["rulings"],
        "Failure classes": sections["Failure classes"],
        "Done-check": role_done_check(first("Done-check"), files),
        "Report cap": first("Report cap"),  # the template's `[agent]` line: an agent has no triage, coordinator or other repo
    }
    head = role_markers(role, rnd, files)
    fields = EXPLORE_FIELDS if role == "explore" else BRIEF_FIELDS
    return "".join(line + "\n" for line in head) + ("\n" if head else "") \
        + "\n\n".join("## %s\n\n%s" % (name, bodies[name]) for name in fields) + "\n"


def refused(role, text, transcript=""):
    """Raises BriefRefused when the guard's brief checks refuse `text` as the brief of `role`. `transcript` is the session
    transcript path the guard reads to back a none found; empty reads as unknown, which the guard does not refuse."""
    import guard
    hits = guard.spawn_brief_hits({"subagent_type": ROLE_AGENT[role], "prompt": text}, transcript)
    if hits:
        raise BriefRefused("%s: %s" % (hits[0][0], hits[0][1]))


def role_row(role, rnd, files):
    """(subagent_type, model, effort) of one role. The round row wins over the role row (decision agent-model-cap); a
    reviewer's first-round row follows the guard marker. Any part the record does not give is "unknown"."""
    import guard
    agent = ROLE_AGENT[role]
    if role == "fix-verifier":
        key = (guard.ROLE_ROUND_FIX, "other")
    else:
        key = (str(rnd), "guard" if role == "reviewer" and rnd == 1 and guard_module_files(files) else "other")
    for pointer in (guard.pointer_checkout(), ROOT):
        rounds = guard.role_round_table(pointer)
        models, efforts = guard.role_model_table(pointer) or {}, guard.role_effort_table(pointer) or {}
        spelled = guard.role_name(models, agent)  # the table spells Plan and Explore with a capital
        model = guard.role_round_model(rounds, agent, *key) or models.get(spelled)
        if not model:
            continue
        row = next((r for r in guard.role_round_rows(pointer) or () if (r[0], r[1], r[2]) == (agent,) + key), None)
        cell = row[4].strip().strip("|").split("|")[3] if row else ""
        word = guard.ROLE_FIRST_WORD.match(cell.replace("`", ""))
        effort = word.group(1).lower() if word else efforts.get(spelled)
        return agent, model, effort or "unknown"
    return agent, "unknown", "unknown"


ROLES = ("lane",) + tuple(ROLE_AGENT) + ("refuter",)


def main(argv):
    ap = argparse.ArgumentParser(description="Print a brief for one roadmap step.")
    ap.add_argument("slug")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--ref", default=ruled_store.STORE_REF)
    ap.add_argument("--topic")
    ap.add_argument("--cap", type=int)
    ap.add_argument("--role", default="lane", choices=ROLES)
    ap.add_argument("--files", nargs="+", default=[])
    ap.add_argument("--round", type=int, choices=(1, 2, 3), dest="rnd")
    ap.add_argument("--prior-work")
    ap.add_argument("--transcript", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.role == "refuter":
        print("brief_from_step: the refuter has no printed brief: it gets the task brief and the plan word for word "
              "(decision plan-refuter)", file=sys.stderr)
        return 2
    other = ROLES[1:]  # every role but the lane
    flags = (("--files", a.files, other), ("--round", a.rnd, ROUND_ROLES), ("--prior-work", a.prior_work, other),
             ("--transcript", a.transcript, other), ("--json", a.json, other))  # (flag, given, the roles it fits)
    misfit = [flag for flag, given, fits in flags if given and a.role not in fits]  # each flag once
    if misfit:
        print("brief_from_step: %s does not apply to --role %s" % (", ".join(misfit), a.role), file=sys.stderr)
        return 2
    try:
        if a.role == "lane":
            out = build(a.slug, a.repo, a.ref, a.topic, a.cap)
        else:
            out = role_brief(a.slug, a.role, a.repo, a.ref, a.topic, a.cap, a.files, a.rnd or 1, a.prior_work)
            refused(a.role, out, a.transcript)
    except NoStep as e:
        print("brief_from_step: %s" % e, file=sys.stderr)
        return 1
    except BriefRefused as e:
        print("brief_from_step: %s" % e, file=sys.stderr)
        return 3
    if a.json:
        agent, model, effort = role_row(a.role, a.rnd or 1, a.files)
        sys.stdout.write(json.dumps({"prompt": out, "subagent_type": agent, "model": model, "effort": effort}) + "\n")
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
