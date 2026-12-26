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
