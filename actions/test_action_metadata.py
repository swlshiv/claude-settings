"""Every actions/*/action.yml must load. GitHub evaluates ${{ }} in action metadata,
so an expression outside runs.steps with/env/run/if, or one naming a context that
composite actions cannot read, breaks the action in every caller repo.
Run: python3 actions/test_action_metadata.py"""
import glob
import json
import os
import re
import unittest

EXPR = re.compile(r"\$\{\{(.*?)\}\}")
KEY = re.compile(r"^(\s*)(?:- )?([\w-]+):(.*)$")
SCALAR_BLOCK = re.compile(r"^\s*[|>][+-]?\d?\s*(#.*)?$")
OK_KEYS = {"with", "env", "run", "if"}
# Context names unavailable in composite action metadata and steps.
BAD_CTX = re.compile(r"(?<![\w.-])(needs|jobs|secrets|strategy|matrix)\b")


def problems(text):
    """Return [(line_no, message)] for one action.yml."""
    out, stack, block = [], [], None  # stack: (indent, key); block: indent of open |/> scalar
    for n, line in enumerate(text.splitlines(), 1):
        indent = len(line) - len(line.lstrip())
        if block is not None and (not line.strip() or indent > block):
            pass  # continuation of the open block scalar: keeps the same stack
        else:
            block = None
            m = KEY.match(line)
            if m and not line.lstrip().startswith("#"):
                ind = len(m[1]) + (2 if line.lstrip().startswith("- ") else 0)
                while stack and stack[-1][0] >= ind:
                    stack.pop()
                stack.append((ind, m[2]))
                if SCALAR_BLOCK.match(m[3]):
                    block = len(m[1])
        keys = [k for _, k in stack]
        allowed = bool(keys) and keys[0] == "runs" and bool(OK_KEYS & set(keys[1:]))
        output_value = len(keys) == 3 and keys[0] == "outputs" and keys[2] == "value"  # a composite's output reads a step's output here
        for e in EXPR.finditer(line):
            if not (allowed or output_value):
                out.append((n, "expression outside runs with/env/run/if: " + e[0]))
            for c in BAD_CTX.finditer(e[1]):
                out.append((n, "context '%s' unavailable in composite actions: %s" % (c[1], e[0])))
    return out


# The upload that keeps a file for later. actions/upload-pages-artifact is another action: the deploy needs its file.
UPLOAD = re.compile(r"^(?:      |    - )uses:\s*[\"']?actions/upload-artifact@")
KEEPS_GREEN = re.compile(r"^(?:      |    - )continue-on-error:\s*true\s*(?:#.*)?$")
RUNS = re.compile(r"^(?:      |    - )run:")
# A `uses:` key line only, so a commented-out or quoted-in-text pin is no pin.
UPLOAD_PIN = re.compile(r"^[ \t]*(?:- )?uses:[ \t]*[\"']?actions/upload-artifact@([^\s\"']+)[\"']?(?:[ \t]+#[ \t]*v(\d+))?", re.M)
NODE24_MAJOR = 6  # the first actions/upload-artifact major that runs on Node 24 by default


def action_files():
    return sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*", "action.yml")))


def steps(text):
    """The lines of each step of one action.yml, split at the `    - ` that opens a step under runs.steps."""
    out, inside = [], False
    for line in text.splitlines():
        if line.rstrip() == "  steps:":
            inside = True
        elif inside and line.startswith("    - "):
            out.append([line])
        elif inside and out:
            out[-1].append(line)
    return out


# The shared checks whose inputs the compliance probe judges, and the file that lists each of those inputs.
SHARED_CHECK_ACTIONS = ("claude-md-cites", "code-check", "ste-lint", "zizmor")
INPUT_LIST = "shared-check-inputs.json"


def input_names(text):
    """The input names of one action.yml."""
    block = re.search(r"^inputs:\n((?:(?:[ \t].*)?\n)*)", text + "\n", re.M)
    return set(re.findall(r"^  ([\w-]+):", block[1], re.M)) if block else set()


class SharedCheckInputs(unittest.TestCase):
    def test_each_input_has_one_row_and_each_row_an_input(self):
        root = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(root, INPUT_LIST)
        self.assertTrue(os.path.isfile(path), "actions/%s is not there" % INPUT_LIST)

        def once(pairs):
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)), "actions/%s holds a key twice: %s" % (INPUT_LIST, keys))
            return dict(pairs)

        with open(path, encoding="utf-8") as fh:
            listed = json.load(fh, object_pairs_hook=once)
        self.assertEqual(sorted(listed), sorted(SHARED_CHECK_ACTIONS))
        for name in SHARED_CHECK_ACTIONS:
            with self.subTest(action=name):
                with open(os.path.join(root, name, "action.yml"), encoding="utf-8") as fh:
                    declared = input_names(fh.read())
                self.assertEqual(sorted(declared - set(listed[name])), [], "an input with no row")
                self.assertEqual(sorted(set(listed[name]) - declared), [], "a row with no input")

    def test_the_input_reader_reads_names_under_inputs_alone(self):
        text = ("name: x\ninputs:\n  a-b:\n    description: >\n      c: d\n\n  e:\n    default: ''\n"
                "outputs:\n  f:\n    value: x\n")
        self.assertEqual(input_names(text), {"a-b", "e"})


class ActionMetadata(unittest.TestCase):
    def test_every_action_yml_loads(self):
        root = os.path.dirname(os.path.abspath(__file__))
        files = sorted(glob.glob(os.path.join(root, "*", "action.yml")))
        self.assertTrue(files)
        bad = []
        for f in files:
            with open(f, encoding="utf-8") as fh:
                for n, msg in problems(fh.read()):
                    bad.append("%s:%d: %s" % (os.path.relpath(f, os.path.dirname(root)), n, msg))
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_an_upload_that_only_keeps_a_measurement_never_fails_the_job(self):
        # A dead artifact service fails the upload after the report is done, and the caller's queue drops the pull request.
        uploads, reports, red = [], [], []
        for f in action_files():
            name = os.path.basename(os.path.dirname(f))
            with open(f, encoding="utf-8") as fh:
                for step in steps(fh.read()):
                    kept = any(KEEPS_GREEN.match(line) for line in step)
                    if any(UPLOAD.match(line) for line in step):
                        uploads.append((name, kept))
                        if not kept:
                            red.append("%s: %s" % (name, step[0].strip()))
                    elif name == "mutation-report" and any(RUNS.match(line) for line in step):
                        reports.append((step[0].strip(), kept))
        self.assertIn("mutation-report", [n for n, _ in uploads], "no upload step was read, so this case probes nothing")
        self.assertEqual(len(reports), 2, "the control reads the report step and the replay step: %s" % reports)
        self.assertEqual([s for s, kept in reports if kept], [],
                         "a report step carries continue-on-error: true, so a red report would pass")
        self.assertEqual(red, [], "an upload step lacks continue-on-error: true (an upload whose file a later job needs "
                                  "is no measurement: exempt it here by name, with the reason)")

    def test_each_upload_pin_runs_on_a_node_that_github_still_supports(self):
        dead = ("      # uses: actions/upload-artifact@aaa # v4\n"
                "      run: echo 'uses: actions/upload-artifact@bbb # v4'\n")
        self.assertEqual(UPLOAD_PIN.findall(dead), [], "a pin in a comment or in a string was read as a live step")
        self.assertEqual(UPLOAD_PIN.findall("    - uses: 'actions/upload-artifact@ccc' # v7\n"
                                            "        uses: actions/upload-artifact@ddd  # v7.0.2\n"),
                         [("ccc", "7"), ("ddd", "7")], "a live uses: line was not read")
        snippets = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "ci-hygiene", "snippets.md")
        pins = {}
        for f in action_files() + [snippets]:
            with open(f, encoding="utf-8") as fh:
                for found in UPLOAD_PIN.finditer(fh.read()):
                    pins.setdefault(os.path.relpath(f, os.path.dirname(snippets)), []).append(found.groups())
        both = {"snippets.md", os.path.join("..", "..", "actions", "mutation-report", "action.yml")}
        self.assertEqual(both - set(pins), set(), "the pins of the action and of the snippets are both read: %s" % pins)
        old = ["%s: @%s # v%s" % (f, sha, major) for f, found in pins.items() for sha, major in found
               if not (major and int(major) >= NODE24_MAJOR)]
        self.assertEqual(old, [], "an upload-artifact pin is older than v%d, or names no version" % NODE24_MAJOR)
        loose = [sha for f, found in pins.items() if f.endswith("action.yml") for sha, _ in found
                 if not re.fullmatch(r"[0-9a-f]{40}", sha)]
        self.assertEqual(loose, [], "a shared action pins upload-artifact by its full commit id")

    def test_detector_fixtures(self):
        ok = ("runs:\n  steps:\n    - env:\n        A: ${{ inputs.a }}\n      run: |\n"
              "        echo ${{ github.token }}: x\n      if: ${{ always() }}\n")
        self.assertEqual(problems(ok), [])
        self.assertEqual(problems("description: x ${{ inputs.a }}\n")[0][0], 1)
        self.assertEqual(problems("runs:\n  steps:\n    - env:\n        A: ${{ toJSON(needs) }}\n")[0][0], 4)
        self.assertEqual(problems("runs:\n  steps:\n    - run: ${{ matrix.x }}\n")[0][0], 3)
        self.assertEqual(problems("runs:\n  steps:\n    - env:\n        A: ${{ inputs.needs }}\n"), [])

    def test_an_output_value_expression_is_allowed_and_no_other_output_expression_is(self):
        # A composite's output reads a step's output in `value`. No other place under outputs or any other top-level key may hold one.
        self.assertEqual(problems("outputs:\n  skip:\n    description: x\n    value: ${{ steps.decide.outputs.skip }}\n"), [],
                         "an output's value expression is the one place under outputs that may hold one")
        self.assertEqual(problems("outputs:\n  skip:\n    description: ${{ inputs.a }}\n")[0][0], 3,
                         "an expression in an output's description is refused")
        self.assertEqual(problems("outputs:\n  skip:\n    sub:\n      value: ${{ steps.x.outputs.y }}\n")[0][0], 4,
                         "a value nested deeper than the output's own value is refused")
        self.assertEqual(problems("inputs:\n  a:\n    value: ${{ inputs.b }}\n")[0][0], 3,
                         "a value under a key other than outputs is refused")
        bad = problems("outputs:\n  skip:\n    value: ${{ needs.x.outputs.y }}\n")
        self.assertEqual(len(bad), 1, "a context composite actions cannot read stays refused under an output's value")
        self.assertIn("context 'needs'", bad[0][1])


if __name__ == "__main__":
    unittest.main()
