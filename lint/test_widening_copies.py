#!/usr/bin/env python3
"""Cases for the copies of the widening definition: the Markdown homes that repeat it, and the string literals of
hooks/question_form.py. Standard library only, and no test runner.

    python3 lint/test_widening_copies.py

WHAT IT PROVES. hooks/shared_names.py holds WIDENING_DEFINITION, the three sentences that define widening (decision
uniform-over-variants). Three Markdown files hold that string verbatim: the decision, the output style
output-styles/shiv-stylisms.md and the skill skills/waiting-page/SKILL.md. The decision question-form.md no longer defines
the term. No string literal in hooks/question_form.py holds a sentence of the definition, so the refusal reasons are built
from the constant. hooks/test_question_form.py checks that the built values hold it.

A copy is compared after one step: each run of whitespace reads as one space, on both sides. A line wrap inside a Markdown
list item then fails no copy. Nothing else is normalised: the words, their order and the punctuation must match.

It runs in the lint family's `checks-3` job, on any pull request whose change touches code or one of the three doc groups,
so a Markdown-only pull request runs it on its own run (not only in the merge queue's run).
"""
import ast
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED_NAMES = os.path.join(ROOT, "hooks", "shared_names.py")
QUESTION_FORM = os.path.join(ROOT, "hooks", "question_form.py")
COPIES = (
    "docs/decisions/uniform-over-variants.md",
    "output-styles/shiv-stylisms.md",
    "skills/waiting-page/SKILL.md",
)
QUESTION_FORM_DECISION = "docs/decisions/question-form.md"
# Phrases of the definition: one from each sentence, and a second from the third, the one the decision paraphrases.
# Each is absent from every other string of hooks/question_form.py, so a literal that holds one is a retyped copy.
ANCHORS = (
    "Widening means",
    "gets alike, with no repo named",
    "unless it lets the",
    "the tool's home, as where it applies",
)


def normalise(text):
    return re.sub(r"\s+", " ", text).strip()


def read(rel):
    """The text of a file under the repo root, or None when it is missing."""
    try:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def definition():
    """shared_names.WIDENING_DEFINITION, or None while the name is missing, not a string, or the module will not load.
    Loaded by path: hooks/shared_names.py is standard library only, and this test never imports the guard."""
    try:
        spec = importlib.util.spec_from_file_location("shared_names_widening_probe", SHARED_NAMES)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:
        return None
    value = getattr(module, "WIDENING_DEFINITION", None)
    return value if isinstance(value, str) else None


def sentences(text):
    return [s for s in re.split(r"(?<=\.) ", normalise(text)) if s]


def first_missing_sentence(text, rendered):
    """The first sentence of the definition that `text` lacks, or None when it holds the whole definition verbatim."""
    flat = normalise(text)
    if normalise(rendered) in flat:
        return None
    for sentence in sentences(rendered):
        if sentence not in flat:
            return sentence
    return sentences(rendered)[0]


def copy_cause(rel, text, rendered):
    missing = first_missing_sentence(text, rendered)
    if missing is None:
        return None
    return "%s does not hold shared_names.WIDENING_DEFINITION verbatim; sentence missing: %r" % (rel, missing)


def literal_strings(source):
    tree = ast.parse(source)
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def literal_hits(source):
    """(anchor, literal) for each string literal of `source` that holds one of ANCHORS, with whitespace read as one space."""
    hits = []
    for literal in literal_strings(source):
        flat = normalise(literal)
        hits.extend((anchor, flat) for anchor in ANCHORS if anchor in flat)
    return hits


def case_uniform_over_variants_holds_the_definition():
    rendered = definition()
    if rendered is None:
        return False, "shared_names has no WIDENING_DEFINITION string, so the decision has no home to copy"
    text = read(COPIES[0])
    if text is None:
        return False, "%s is missing" % COPIES[0]
    cause = copy_cause(COPIES[0], text, rendered)
    return cause is None, cause or "%s holds WIDENING_DEFINITION verbatim" % COPIES[0]


def case_shiv_stylisms_holds_the_definition():
    rendered = definition()
    if rendered is None:
        return False, "shared_names has no WIDENING_DEFINITION string, so the output style has no home to copy"
    text = read(COPIES[1])
    if text is None:
        return False, "%s is missing" % COPIES[1]
    cause = copy_cause(COPIES[1], text, rendered)
    return cause is None, cause or "%s holds WIDENING_DEFINITION verbatim" % COPIES[1]


def case_page_skill_holds_the_definition():
    rendered = definition()
    if rendered is None:
        return False, "shared_names has no WIDENING_DEFINITION string, so the skill has no home to copy"
    text = read(COPIES[2])
    if text is None:
        return False, "%s is missing" % COPIES[2]
    cause = copy_cause(COPIES[2], text, rendered)
    return cause is None, cause or "%s holds WIDENING_DEFINITION verbatim" % COPIES[2]


def case_question_form_decision_no_longer_defines_widening():
    # The decision holds no phrase of the definition. Its paraphrase keeps phrases from the second and third sentences,
    # so the check reads every phrase in ANCHORS, not the opening alone. Its pointer to uniform-over-variants stays.
    text = read(QUESTION_FORM_DECISION)
    if text is None:
        return False, "%s is missing" % QUESTION_FORM_DECISION
    flat = normalise(text)
    held = [anchor for anchor in ANCHORS if anchor in flat]
    if held:
        return False, ("%s still defines widening: it holds %r, a phrase of WIDENING_DEFINITION"
                       % (QUESTION_FORM_DECISION, held[0]))
    return True, "%s holds no phrase of WIDENING_DEFINITION" % QUESTION_FORM_DECISION


def case_question_form_literals_hold_no_sentence_of_the_definition():
    rendered = definition()
    if rendered is None:
        return False, "shared_names has no WIDENING_DEFINITION string, so there is no sentence to look for"
    # Scope first (P7): the definition is three sentences, and each anchor sits in one of them, before a literal is judged.
    sentence_count = len(sentences(rendered))
    if sentence_count != 3:
        return False, "WIDENING_DEFINITION has %d sentences, not the three that define widening" % sentence_count
    unanchored = [a for a in ANCHORS if not any(a in s for s in sentences(rendered))]
    if unanchored:
        return False, "no sentence of WIDENING_DEFINITION holds the anchor %r" % (unanchored[0],)
    source = read(os.path.relpath(QUESTION_FORM, ROOT))
    if source is None:
        return False, "hooks/question_form.py is missing"
    hits = literal_hits(source)
    if hits:
        anchor, literal = hits[0]
        return False, ("hooks/question_form.py has a string literal with the anchor %r, a sentence of WIDENING_DEFINITION: "
                       "build it from the constant, not typed again. Literal: %r" % (anchor, literal[:120]))
    return True, "hooks/question_form.py holds no string literal with a sentence of WIDENING_DEFINITION"


def case_control_copy_check_passes_a_wrapped_copy_and_fails_a_paraphrase():
    # Green control: the matcher above passes a copy that the Markdown wraps, and fails a copy that rewords one word.
    rendered = definition()
    if rendered is None:
        return False, "shared_names has no WIDENING_DEFINITION string, so the control has nothing to wrap"
    cut = rendered.index(" ", 40)
    wrapped = "- an item in a list: " + rendered[:cut] + "\n     " + rendered[cut + 1:] + " (end of item)"
    reworded = rendered.replace("Never flag", "Do not flag", 1)
    if first_missing_sentence(wrapped, rendered) is not None:
        return False, "the matcher fails a copy that a line wrap splits"
    if first_missing_sentence(reworded, rendered) is None:
        return False, "the matcher passes a copy with one word reworded"
    return True, "the matcher passes a wrapped copy and fails a reworded one"


def case_control_literal_reader_sees_the_reason_text():
    # Green control: the literal reader finds the text of the refusal reasons, so the scan above is not empty by accident.
    source = read(os.path.relpath(QUESTION_FORM, ROOT))
    if source is None:
        return False, "hooks/question_form.py is missing"
    found = any("A pick never names an option" in normalise(s) for s in literal_strings(source))
    return found, "the literal reader finds the text of WIDENS_REASON in hooks/question_form.py"


CASES = [
    ("(w1) uniform-over-variants.md holds WIDENING_DEFINITION verbatim", case_uniform_over_variants_holds_the_definition),
    ("(w2) output-styles/shiv-stylisms.md holds WIDENING_DEFINITION verbatim", case_shiv_stylisms_holds_the_definition),
    ("(w3) skills/waiting-page/SKILL.md holds WIDENING_DEFINITION verbatim", case_page_skill_holds_the_definition),
    ("(w4) question-form.md no longer defines widening", case_question_form_decision_no_longer_defines_widening),
    ("(w5) question_form.py holds no string literal with a sentence of WIDENING_DEFINITION",
     case_question_form_literals_hold_no_sentence_of_the_definition),
    ("(w6) control: the copy matcher passes a wrapped copy and fails a reworded one",
     case_control_copy_check_passes_a_wrapped_copy_and_fails_a_paraphrase),
    ("(w7) control: the literal reader sees the text of WIDENS_REASON", case_control_literal_reader_sees_the_reason_text),
]


def main() -> int:
    print("widening copies cases, %d in all" % len(CASES))
    failed = 0
    for name, run in CASES:
        try:
            ok, note = run()
        except Exception as error:
            ok, note = False, "case raised %s: %s" % (type(error).__name__, error)
        failed += 0 if ok else 1
        print("%s  %s  (%s)" % ("PASS" if ok else "FAIL", name, note))
    print()
    if failed:
        print("test_widening_copies FAIL: %d of %d cases wrong" % (failed, len(CASES)))
        return 1
    print("test_widening_copies PASS: %d of %d cases right" % (len(CASES), len(CASES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
