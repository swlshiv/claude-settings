#!/usr/bin/env python3
"""Prints a lane brief for one roadmap step, filled into templates/brief.md. Standard library only.

    python3 brief_from_step.py SLUG [--repo DIR] [--ref REF] [--topic SLUG] [--cap N]
        [--role R] [--files PATH...] [--round N] [--prior-work TEXT] [--json]

The step is roadmap/data/steps/SLUG.json at REF in DIR (default: the current folder at origin/roadmap). The rulings
are the store's entries (lint/ruled_store.py) whose step is SLUG, open or closed, plus each entry whose id or alias the
step note names. Each ruling prints with its quote word for word, its time and its source.

A step file has no field for files or a topic, and an optional `done_check` (text) and `ci_only` (true). The tool prints
a marker for each one missing, for the coordinator to fill, and invents nothing; `ci_only` adds `proved at batch CI`. Under Files it lists only the paths the step note names; it copies no other note text.
An absent or unreadable store prints `Rulings: unknown (store ...)`, never "no rulings".

`--role lane` (the default) prints the lane brief above. `--role builder|test-author|reviewer|fix-verifier` prints that
agent's brief instead: the `## ` headings are BRIEF_FIELDS (hooks/shared_names.py), their bodies the matching sections of
the same template, and the lane-only lines stay out. Its first line is the marker the role needs (`Round N of 3` from
`--round N` for a builder or reviewer when N is 2 or 3, `Fix check` for a fix verifier, `Guard or check: yes` when a `--files`
path is a guard module). `--files` lists the paths under Files and puts the suites `mutate_guard.py --tests-for` names
for each under Done-check. `--prior-work` fills the Prior work line. `--json` prints {prompt, subagent_type, model,
effort}, the model and effort from the round rows and the role rows of decision agent-model-cap. The brief is judged by
guard.spawn_brief_hits before it prints, so a printed brief is one the guard lets through. `--role refuter` prints
nothing: its brief is the task and the plan word for word (decision plan-refuter).

Exit 0 with the brief on stdout; exit 1 when the step file is missing or unreadable; exit 2 on a bad argument; exit 3
when the guard's brief checks refuse the brief (the rule and its reason on stderr).
Cost: four git reads: the two of ruled_store.read_store, one more ls-tree of the ruling folder to count unreadable
files, and one cat-file --batch for the step. No file is written.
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
from shared_names import BRIEF_FIELDS, FIX_CHECK_MARKER, REVIEW_GUARD_MARKER  # noqa: E402  a brief's headings and markers

TEMPLATE = os.path.join(HERE, "..", "templates", "brief.md")  # the one template
FILES_MARKER = "<coordinator names the files>"
CHECK_MARKER = "<coordinator names the check that proves done>"
TOPIC_MARKER = "<topic-slug>"
PROVED = "proved at batch CI"  # the Done-check form for a check only batch CI can prove
CI_ONLY_LINE = "[ci_only] "  # a template line that prints only when the step sets ci_only
PARAPHRASE = "(paraphrase, no owner quote)"
# A file name in step-note text; the same shape the test reads as "a path".
PATH = re.compile(r"[\w./~-]+\.(?:py|md|json|sh|mjs|js|yml|yaml|html|txt|tmpl)\b")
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


def ruling_line(entry):
    quote = entry.get("quote")
    when = "%s, %s" % (entry.get("at", "?"), entry.get("source", "?"))
    mark = " [closed]" if entry.get("status") == "closed" else ""
    if isinstance(quote, str) and quote.strip():
        return '- %s%s: "%s" (%s)' % (entry.get("id", "?"), mark, quote, when)
    return "- %s%s: %s %s (%s)" % (entry.get("id", "?"), mark, " ".join(str(entry.get("ruling", "")).split()),
                                   PARAPHRASE, when)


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
    lines += [ruling_line(e) for e in found]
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


def fill(template, values, step):
    """`template` with its placeholders filled. One pass, so a quote that holds `{{x}}` is never filled again."""
    keep = step.get("ci_only") is True  # the batch-CI rule shows only for a step with such a check
    lines = [l for l in template.split("\n") if keep or not l.startswith(CI_ONLY_LINE)]
    template = "\n".join(l[len(CI_ONLY_LINE):] if l.startswith(CI_ONLY_LINE) else l for l in lines)
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def read_template():
    with open(TEMPLATE, encoding="utf-8") as f:
        return f.read()


def build(slug, repo=".", ref=ruled_store.STORE_REF, topic=None, cap=None):
    """The brief text for step `slug`. Raises NoStep when the step file cannot be read."""
    step = read_step(slug, repo, ref)
    return fill(read_template(), step_values(slug, step, repo, ref, topic, cap), step)


# The brief of one agent role. Each body is the template's own section; a role keeps the first paragraph of Done-check,
# where the rest is the lane's own process.
ROLE_AGENT = {"builder": "builder", "test-author": "test-author", "reviewer": "reviewer", "fix-verifier": "reviewer"}
BUILD_ROLES = ("builder", "test-author")  # their brief needs a Prior work line
ROUND_ROLES = ("builder", "reviewer")  # a brief for these may open with `Round N of 3`
ROLE_TASK_LINE = {  # the line a role's Task adds, for the coordinator to fill
    "test-author": "Old sha for the red run: <coordinator names the base commit>",
    "reviewer": "PR and head: <coordinator names the pull request and its head sha>",
    "fix-verifier": "PR and head: <coordinator names the pull request and its head sha>",
}
PRIOR_WORK_PREFIX = "Prior work:"
# A spawned agent has no triage or coordinator to send to and no other repo to port to, so its report line is its own.
ROLE_REPORT = "Time: `~/.claude/bin/now-central`. Succinct, big rocks%s: Done, Deviations, Input Needed, Next."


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
    import subprocess
    suites, unknown = set(), []
    for path in files:
        done = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "mutate_guard.py"), "--tests-for", path],
                              capture_output=True, text=True, cwd=ROOT, timeout=120)
        lines = [l.strip() for l in done.stdout.splitlines() if l.strip()]
        if done.returncode != 0 or any(l.startswith("ERROR") for l in lines):
            unknown.append("unknown (suites for %s)" % path)
        else:
            suites.update(lines)
    return sorted(suites) + unknown


def role_markers(role, rnd, files):
    """The marker lines a role's brief opens with, in order: its round or fix-check marker, then the guard marker."""
    lines = []
    if role == "fix-verifier":
        lines.append(FIX_CHECK_MARKER)
    elif role in ROUND_ROLES and rnd > 1:
        lines.append("Round %d of 3" % rnd)
    if guard_module_files(files):
        lines.append(REVIEW_GUARD_MARKER)
    return lines


def role_task(body, role, prior_work):
    """The Task body for a role: the Prior work line filled from `prior_work`, else kept as the template's placeholder for
    a build role (the guard refuses it, so the printer names the missing search), else left out; and the role's own line."""
    out = []
    for line in body.split("\n"):
        if not line.startswith(PRIOR_WORK_PREFIX):
            out.append(line)
        elif prior_work:
            out.append("%s %s" % (PRIOR_WORK_PREFIX, prior_work))
        elif role in BUILD_ROLES:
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
    sections = template_sections()
    files = list(files)
    bodies = {
        "Task": role_task(fill(sections["Task"], values, step), role, prior_work),
        "Files": role_files(values["files"], files),
        "Rulings": values["rulings"],
        "Failure classes": sections["Failure classes"],
        "Done-check": role_done_check(fill(sections["Done-check"].split("\n\n")[0], values, step), files),
        "Report cap": ROLE_REPORT % values["cap"],
    }
    head = role_markers(role, rnd, files)
    return "".join(line + "\n" for line in head) + ("\n" if head else "") \
        + "\n\n".join("## %s\n\n%s" % (name, bodies[name]) for name in BRIEF_FIELDS) + "\n"


def refused(role, text):
    """Raises BriefRefused when the guard's brief checks refuse `text` as the brief of `role`."""
    import guard
    hits = guard.spawn_brief_hits({"subagent_type": ROLE_AGENT[role], "prompt": text}, "")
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
        model = guard.role_round_model(rounds, agent, *key) or (guard.role_model_table(pointer) or {}).get(agent)
        if not model:
            continue
        row = next((r for r in guard.role_round_rows(pointer) or () if (r[0], r[1], r[2]) == (agent,) + key), None)
        cell = row[4].strip().strip("|").split("|")[3] if row else ""
        word = guard.ROLE_FIRST_WORD.match(cell.replace("`", ""))
        effort = word.group(1).lower() if word else (guard.role_effort_table(pointer) or {}).get(agent)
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
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.role == "refuter":
        print("brief_from_step: the refuter has no printed brief: it gets the task brief and the plan word for word "
              "(decision plan-refuter)", file=sys.stderr)
        return 2
    misfit = [flag for flag, given in (("--files", a.files), ("--round", a.rnd), ("--prior-work", a.prior_work),
                                       ("--json", a.json)) if given] if a.role == "lane" else []
    if a.rnd and a.role not in ROUND_ROLES:
        misfit.append("--round")
    if misfit:
        print("brief_from_step: %s does not apply to --role %s" % (", ".join(misfit), a.role), file=sys.stderr)
        return 2
    try:
        if a.role == "lane":
            out = build(a.slug, a.repo, a.ref, a.topic, a.cap)
        else:
            out = role_brief(a.slug, a.role, a.repo, a.ref, a.topic, a.cap, a.files, a.rnd or 1, a.prior_work)
            refused(a.role, out)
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
