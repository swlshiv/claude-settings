"""The `Step:` lines of a pull request body, the one reader of them (decision stalled-steps).

    Step: <id> done: <check that proves it> [covers #N]
    Step: <id> left <session, owner or trial>: <what remains>
    Step: none: <why>
    Step: none: <id> in <owner>/<repo>      (a step of another repo)

The body reads as body_paragraphs (lint/check_silent_undo.py) reads it, every paragraph: fenced blocks and <!-- -->
comments drop out. A line starts `Step:` with at most three spaces before it (more is a code block).
`refuse` is what `merge N --ready` refuses (the record's "The refusal").
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(ROOT / "lint"))
try:
    from check_silent_undo import body_paragraphs  # noqa: E402  the one home of how a PR body reads
finally:
    sys.path.remove(str(ROOT / "lint"))

LINE = re.compile(r"^ {0,3}Step:")
ID = r"(?!none\b(?![.-]))(?P<id>[\w.-]+)"
FORMS = (
    ("done", re.compile(r"Step: %s done: (?!covers #\d+$)(?P<text>\S.*?)(?: covers #(?P<covers>\d+))?" % ID)),
    ("left", re.compile(r"Step: %s left (?P<who>session|owner|trial): (?P<text>\S.*)" % ID)),
    ("none", re.compile(r"Step: none: (?P<text>\S.*)")),
)
# A `Step:` line with a bullet, a quote mark, bold or a backtick in front. Only one that goes on like a form counts, so
# prose about the `Step:` line does not.
MARKED = re.compile(r"\s*(?:(?:[-*+>]|\d+[.)])\s+)*[*_`]*Step[*_`]*:[*_`\s]*(?:none\b|[\w.-]+[*_`]*\s+(?:done|left)\b)")

NONE_ELSEWHERE = re.compile(r"[\w.-]+ in (?P<repo>[\w.-]+/[\w.-]+)")  # the text of a `none` line that names another repo's step
NONE_ELSEWHERE_FORM = "Step: none: <id> in <owner>/<repo>"

STEP_CITE = "(decision stalled-steps, each pull request says done or what is left)"
STEP_FORMS = "`Step: <id> done: <check that proves it>`, `Step: <id> left <session, owner or trial>: <what remains>` or `Step: none: <why>`"


def _body_lines(body):
    return [raw for paragraph in body_paragraphs(body or "") for raw in paragraph.splitlines()]


def _step_lines(body):
    """(text, kind, match) for each `Step:` line; kind and match are None for a line that has none of the forms."""
    for raw in _body_lines(body):
        if LINE.match(raw):
            text = raw.strip()
            yield (text, *next(((kind, hit) for kind, form in FORMS if (hit := form.fullmatch(text))), (None, None)))


def parse(body):
    """(lines, bad): one {"id", "kind", "who", "text", "covers"} for each valid line, in body order, and each `Step:`
    line that has none of the forms."""
    lines, bad = [], []
    for text, kind, hit in _step_lines(body):
        if not hit:
            bad.append(text)
            continue
        found = hit.groupdict()
        covers = found.get("covers")
        lines.append({"id": found.get("id"), "kind": kind, "who": found.get("who"), "text": found["text"],
                      "covers": int(covers) if covers else None})
    return lines, bad


def valid(body):
    """Each valid `Step:` line as the body writes it, in body order: what another text quotes."""
    return [text for text, _kind, hit in _step_lines(body) if hit]


def marked(body):
    """Each line that would be a `Step:` line but for a bullet, bold or a backtick in front."""
    return [raw.strip() for raw in _body_lines(body) if not LINE.match(raw) and MARKED.match(raw)]


def refuse(m, root, n, host, info):
    """Raises m.Stop when the `Step:` lines of the body of pull request `n` (info["body"]) break a rule of the decision: no line or a
    malformed one, an id that names no step, `none` on a lane/ branch (save one for another repo's step) or where a step's `pr` is `n`,
    `done` on a step with an open part, or `done` on a step whose wait another pull request left, without `covers #N`. The steps are those
    on origin's record branch, fetched first. A repo with no such branch or no step file has no check. A roadmap that cannot be read prints
    one unknown line and refuses nothing.
    `m` is merge.py's family view (its git, say, Stop and record reads); `host` names this repo for a `none` line of another repo's step.
    Cost: one fetch of the record branch and the two git starts of ruled_store.step_records; a `done` line on a step with `parts` also loads
    the roadmap build; a `none` line of another repo's step on a lane/ branch may read the repo's name from GitHub once."""
    def unread(why):
        m.say(f"merge: unknown roadmap steps ({why}), so the `Step:` lines of #{n} are not checked for this and nothing is refused.")

    ref, why = m.ruled_store.store_ref(root)
    if why:
        return unread(why)
    c, out = m.git(root, "fetch", "-q", "origin", m.branch_refspec(ref.partition("/")[2]))
    if c:
        if "couldn't find remote ref" in out:  # no record branch: no roadmap
            return None
        return unread(f"git fetch of {ref} failed: {' '.join(out.split())[:200]}")
    steps, state, bad_files = m.ruled_store.step_records(root)
    if state == "absent" or state == "ok" and not steps and not bad_files:
        return None
    if state != "ok":
        return unread(state)
    lines, malformed = parse(info.get("body"))
    unstarted = marked(info.get("body"))
    problems = [f"`{text}` has none of the three forms of a `Step:` line: {STEP_FORMS}." for text in malformed]
    problems += [f"`{text}` is not read: the line must start with `Step:`, with no bullet, bold or backtick before or around it." for text in unstarted]
    if not lines and not malformed and not unstarted:
        problems.append(f"the body has no `Step:` line. Add one outside any code block or comment: {STEP_FORMS}.")
    left = {line["id"] for line in lines if line["kind"] == "left"}
    build = None
    for line in lines:
        sid = line["id"]
        if line["kind"] == "none":
            named = sorted(k for k, s in steps.items() if type(s.get("pr")) is int and s["pr"] == n)
            told = f"the `pr` field of step {', '.join(named)} names #{n}" if named else None
            if not told and info["branch"].startswith("lane/"):
                other = NONE_ELSEWHERE.fullmatch(line["text"])
                if not other:
                    told = f"{info['branch']} is a lane branch"
                else:
                    try:
                        here = m.repo_full_name(host)
                    except (ValueError, KeyError, TypeError) as error:
                        told = f"{info['branch']} is a lane branch and this repo's name is unknown ({type(error).__name__}), so it cannot be told from {other['repo']}"
                    else:
                        if other["repo"].rstrip(".").lower().removesuffix(".git") == here.lower():
                            told = f"{info['branch']} is a lane branch and {other['repo']} is this repo"
            if told:
                problems.append(f"`Step: none: {line['text']}` is refused: {told}. Write a `done` or `left` line for the step; where the roadmap has none, "
                                f"ask triage to file one. A lane for a step of another repo writes `{NONE_ELSEWHERE_FORM}`.")
            continue
        if f"{sid}.json" in bad_files:
            unread(f"the step file {sid}.json is no JSON object")
            continue
        if sid not in steps:
            problems.append(f"`Step: {sid}` names no step on {ref}. Write the id of a step; where the roadmap has none, ask triage to file one.")
            continue
        if line["kind"] != "done" or sid in left:  # a `left` line for the step beats its `done` line, as the close reads them
            continue
        step = steps[sid]
        wait = step.get("wait")
        by = wait.get("pr") if isinstance(wait, dict) else None
        if type(by) is int and by not in (n, line["covers"]):
            problems.append(f"`Step: {sid} done`: step {sid} waits on what #{by} left. End the line with `covers #{by}` if this pull request finishes it, else write a `left` line.")
        if isinstance(step.get("parts"), list):
            try:
                build = build or m.load_roadmap_build()  # parts_done's one home
            except Exception as error:
                unread(f"the roadmap build did not load: {type(error).__name__}: {error}")
                continue
            if not build.parts_done(steps, step):
                problems.append(f"`Step: {sid} done`: step {sid} has a part that is not done. Write a `left` line for it, or a line for the part this pull request finishes.")
    if problems:
        raise m.Stop("\n".join([f"the `Step:` lines of #{n} are refused {STEP_CITE}:", *problems,
                                f"#{n} stays a draft and nothing was pushed. Edit the pull request body (no push), then run this again."]))
    return None
