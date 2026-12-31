#!/usr/bin/env python3
"""Cases for lint/find_time_pinned.py. Standard library only.

    python3 lint/test_find_time_pinned.py

Each case writes a small fixture folder of plain files under the run folder and runs the real finder
on it. The cases cover the four categories for Python, JS/TS and Swift, the must-stay-clean list, the
scanner traps of building-scanner-respects-strings, test-file selection, the text and JSON output, and
the exit codes, and the keep marker. The JS trap table that the scanner suite shares is in lint/test_scanner_traps.mjs.
"""
import ast
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(HERE, "find_time_pinned.py")
RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard (one run folder per test run)

PY_SLEEP = "time.sleep(1)"
JS_SLEEP = "await new Promise((r) => setTimeout(r, 500));"
SWIFT_SLEEP = "Thread.sleep(forTimeInterval: 0.5)"
PY_CLOCKS = [
    "time.time", "time.monotonic", "time.perf_counter", "time.process_time",
    "time.time_ns", "time.monotonic_ns", "time.perf_counter_ns",
    "datetime.now", "datetime.utcnow", "datetime.datetime.now",
]
SWIFT_CLOCKS = [
    "Date()", "CFAbsoluteTimeGetCurrent()", "DispatchTime.now()",
    "ProcessInfo.processInfo.systemUptime", "mach_absolute_time()",
    "ContinuousClock.now", "SuspendingClock.now",
    "start.timeIntervalSinceNow", "start.duration(to: .now)",
]
SUMMARY_ZERO = "0 time-pinned in 0 files (sleep 0, elapsed-assert 0, test-cap 0, wait-cap 0); 0 unread"


def summary_line(total, files, sleep=0, elapsed=0, hang_guards=0, unread=0):
    """The one summary line. A hang guard (test-cap or wait-cap) is its own count: it is never added to the
    total or the file count, and it is not a kind in the parenthesised list (test-practices P5)."""
    return ("%d time-pinned in %d files (sleep %d, elapsed-assert %d); "
            "hang guards %d (allowed; check each cap sits well above the run); %d unread"
            % (total, files, sleep, elapsed, hang_guards, unread))


def assert_summary(case, stdout, expected):
    """The summary is the last line. The total and the file count come first, so a hang guard counted there
    fails with that cause alone. Then the whole line, so a changed kinds list or hang guards count fails
    with the summary-form cause alone."""
    last = (stdout.splitlines() or [""])[-1]
    case.assertEqual(last.split(" (", 1)[0], expected.split(" (", 1)[0],
                     "a hang guard or test-cap is counted in the time-pinned total or files")
    case.assertEqual(last, expected, "the summary line is not the pinned form")


def src(*lines):
    return "\n".join(lines) + "\n"


def put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def lineno(text, needle):
    """The 1-based line that holds needle. The needle must be unique in the fixture."""
    hits = [n for n, line in enumerate(text.split("\n"), 1) if needle in line]
    assert len(hits) == 1, (needle, hits)
    return hits[0]


def pinned(path, text, *pairs):
    """The expected (path, line, category) rows. Each pair is (needle, category)."""
    return {(path, lineno(text, needle), cat) for needle, cat in pairs}


def run(root, *extra, env=None):
    if not os.path.isfile(MODULE):
        raise AssertionError("lint/find_time_pinned.py is missing (the tool is not built)")
    return subprocess.run(
        [sys.executable, MODULE, root, *extra], capture_output=True, text=True, timeout=60, env=env,
    )


class FinderCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.root = os.path.join(self.tmp.name, "repo")
        os.makedirs(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        put(self.root, rel, text)

    def report(self, *extra):
        proc = run(self.root, "--json", *extra)
        self.assertIn(proc.returncode, (0, 1), proc.stdout + proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def rows(self, out):
        return {(f["path"], f["line"], f["category"]) for f in out["findings"]}


# ---- Python: ast-based categories -------------------------------------------------------------

class PythonCategoriesTest(FinderCase):
    def test_sleep_is_flagged_except_a_zero_yield(self):
        text = src(
            "import asyncio",
            "import time",
            "from time import sleep",
            "",
            "def test_wait(delay):",
            "    time.sleep(0.5)",
            "    time.sleep(delay)",
            "    sleep(2)",
            "    time.sleep(0)",
            "    time.sleep(0.0)",
            "",
            "async def test_async():",
            "    await asyncio.sleep(0.2)",
            "    await asyncio.sleep(0)",
            "    await asyncio.sleep(0.0)",
        )
        self.put("tests/test_wait.py", text)
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertEqual(self.rows(out), pinned(
            "tests/test_wait.py", text,
            ("time.sleep(0.5)", "sleep"), ("time.sleep(delay)", "sleep"),
            ("sleep(2)", "sleep"), ("asyncio.sleep(0.2)", "sleep"),
        ))

    def test_bare_sleep_needs_an_import(self):
        text = src("def sleep(seconds):", "    return seconds", "", "def test_local():", "    sleep(1)")
        self.put("tests/test_local.py", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_elapsed_assert_on_a_clock_or_a_tainted_name(self):
        text = src(
            "import time",
            "",
            "def test_budget():",
            "    t0 = time.monotonic()",
            "    elapsed = time.monotonic() - t0",
            "    assert elapsed < 1",
            "    assert time.time() < 0",
        )
        self.put("tests/test_budget.py", text)
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertEqual(self.rows(out), pinned(
            "tests/test_budget.py", text,
            ("assert elapsed < 1", "elapsed-assert"), ("assert time.time() < 0", "elapsed-assert"),
        ))

    def test_elapsed_taint_repeats_until_no_change(self):
        text = src(
            "import time",
            "",
            "def test_chain():",
            "    a = time.time()",
            "    b = a + 1",
            "    c = b * 2",
            "    assert c < 0",
        )
        self.put("tests/test_chain.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_chain.py", text, ("assert c < 0", "elapsed-assert")))

    def test_elapsed_assert_call_whose_name_starts_with_assert(self):
        text = src(
            "import time",
            "import unittest",
            "",
            "class BudgetTest(unittest.TestCase):",
            "    def test_budget(self):",
            "        t0 = time.perf_counter()",
            "        self.assertLess(time.perf_counter() - t0, 2)",
            "        self.assertEqual(len([]), 0)",
        )
        self.put("tests/test_budget.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_budget.py", text, ("self.assertLess(", "elapsed-assert")))

    def test_elapsed_assert_reads_each_clock(self):
        lines = ["import datetime", "import time", ""]
        for i, clock in enumerate(PY_CLOCKS):
            lines += [f"def test_{i}():", f"    t = {clock}()", f"    assert {clock}() < t", ""]
        text = src(*lines)
        self.put("tests/test_clocks.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_clocks.py", text,
            *[(f"assert {c}() < t", "elapsed-assert") for c in PY_CLOCKS]))

    def test_elapsed_assert_on_a_bare_imported_clock(self):
        text = src(
            "from time import monotonic",
            "",
            "def test_budget():",
            "    t0 = monotonic()",
            "    assert monotonic() - t0 < 1",
        )
        self.put("tests/test_budget.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_budget.py", text, ("assert monotonic() - t0 < 1", "elapsed-assert")))

    def test_taint_stays_inside_one_function(self):
        text = src(
            "import time",
            "",
            "def stamp():",
            "    t = time.time()",
            "    return t",
            "",
            "def test_value():",
            "    t = 5",
            "    assert t < 0",
        )
        self.put("tests/test_scope.py", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_test_cap_forms(self):
        text = src(
            "import pytest",
            "import signal",
            "import timeout_decorator",
            "from timeout_decorator import timeout",
            "",
            "pytestmark = pytest.mark.timeout(10)",
            "",
            "@pytest.mark.timeout(5)",
            "def test_a():",
            "    pass",
            "",
            "@timeout(5)",
            "def test_b():",
            "    pass",
            "",
            "@timeout_decorator.timeout(5)",
            "def test_c():",
            "    pass",
            "",
            "def test_d():",
            "    signal.alarm(3)",
            "    signal.setitimer(signal.ITIMER_REAL, 2)",
        )
        self.put("tests/test_caps.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_caps.py", text,
            ("pytestmark = pytest.mark.timeout(10)", "test-cap"),
            ("@pytest.mark.timeout(5)", "test-cap"),
            ("@timeout(5)", "test-cap"),
            ("@timeout_decorator.timeout(5)", "test-cap"),
            ("signal.alarm(3)", "test-cap"),
            ("signal.setitimer(", "test-cap"),
        ))

    def test_wait_cap_keyword_timeout_number(self):
        text = src(
            "import subprocess",
            "",
            "def test_waits(p, q, t, ev, cmd):",
            "    subprocess.run(cmd, timeout=5)",
            "    p.wait(timeout=3)",
            "    q.get(timeout=1)",
            "    t.join(timeout=2)",
            "    ev.wait(timeout=1)",
            "    q.get(timeout=-1)",
            "    subprocess.run(cmd, timeout=LIMIT)",
        )
        self.put("tests/test_waits.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_waits.py", text,
            ("subprocess.run(cmd, timeout=5)", "wait-cap"), ("p.wait(timeout=3)", "wait-cap"),
            ("q.get(timeout=1)", "wait-cap"), ("t.join(timeout=2)", "wait-cap"),
            ("ev.wait(timeout=1)", "wait-cap"), ("q.get(timeout=-1)", "wait-cap"),
        ))


class PythonCleanTest(FinderCase):
    def test_patterns_in_comments_and_strings_are_clean(self):
        text = src(
            "import time",
            "# time.sleep(1) in a comment",
            "NOTE = 'time.sleep(1) in a string'",
            "BLOCK = '''",
            "time.sleep(1)",
            "'''",
            "",
            "def test_docs():",
            "    '''Docstring: assert time.time() > 0 and time.sleep(2)'''",
            "    msg = \"Don't wait: time.sleep(2)\"",
            "    assert msg",
        )
        self.put("tests/test_docs.py", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_quote_in_text_does_not_hide_the_defect(self):
        text = src("import time", "msg = \"Don't wait\"", "time.sleep(1)")
        self.put("tests/test_quote.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_quote.py", text, ("time.sleep(1)", "sleep")))

    def test_clock_without_an_assert_is_clean(self):
        text = src(
            "import logging",
            "import time",
            "",
            "log = logging.getLogger(__name__)",
            "",
            "def test_log():",
            "    t0 = time.monotonic()",
            "    log.info('took %s', time.monotonic() - t0)",
            "    print(time.time())",
        )
        self.put("tests/test_log.py", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))


# ---- JS/TS: masker then patterns ----------------------------------------------------------------

class JsCategoriesTest(FinderCase):
    def test_sleep_forms(self):
        text = src(
            "test('waits', async () => {",
            "  " + JS_SLEEP,
            "  await sleep(250);",
            "  await delay(100);",
            "  await wait(75);",
            "  await setTimeoutPromise(60);",
            "  await setTimeout(40);",
            "  setTimeout(done, 1000);",
            "  Atomics.wait(view, 0, 0, 100);",
            "});",
        )
        self.put("tests/waits.test.js", text)
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertEqual(self.rows(out), pinned(
            "tests/waits.test.js", text,
            ("setTimeout(r, 500)", "sleep"), ("await sleep(250)", "sleep"),
            ("await delay(100)", "sleep"), ("await wait(75)", "sleep"),
            ("await setTimeoutPromise(60)", "sleep"), ("await setTimeout(40)", "sleep"),
            ("setTimeout(done, 1000)", "sleep"), ("Atomics.wait(", "sleep"),
        ))

    def test_fake_timers_skip_sleep_findings(self):
        text = src(
            "vi.useFakeTimers();",
            JS_SLEEP,
        )
        self.put("tests/fake.test.js", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_fake_timers_skip_only_the_sleep(self):
        text = src(
            "jest.useFakeTimers();",
            "const t0 = Date.now();",
            JS_SLEEP,
            "expect(Date.now() - t0).toBeLessThan(100);",
        )
        self.put("tests/fake.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/fake.test.js", text, ("expect(Date.now() - t0)", "elapsed-assert")))

    def test_elapsed_assert_on_expect_or_assert_calls(self):
        text = src(
            "const t0 = Date.now();",
            "const dt = performance.now() - t0;",
            "expect(dt).toBeLessThan(100);",
            "assert(new Date() < t0);",
            "assert.ok(process.hrtime.bigint() < 0n);",
            "expect(Date.now()).toBeLessThan(0);",
            "const hr = process.hrtime();",
            "assert.strictEqual(hr.length, 2);",
        )
        self.put("tests/timing.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/timing.test.js", text,
            ("expect(dt)", "elapsed-assert"), ("assert(new Date()", "elapsed-assert"),
            ("assert.ok(process.hrtime.bigint()", "elapsed-assert"),
            ("expect(Date.now()).toBeLessThan", "elapsed-assert"),
            ("assert.strictEqual(hr.length", "elapsed-assert"),
        ))

    def test_elapsed_taint_repeats_in_js(self):
        text = src(
            "const a = Date.now();",
            "let b = a + 1;",
            "var c = b * 2;",
            "expect(c).toBeLessThan(0);",
        )
        self.put("tests/chain.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/chain.test.js", text, ("expect(c)", "elapsed-assert")))

    def test_test_cap_forms(self):
        text = src(
            "jest.setTimeout(10000);",
            "vi.setConfig({ testTimeout: 10000 });",
            "describe('suite', function () {",
            "  this.timeout(5000);",
            "});",
            "it('slow', async () => {}, 5000);",
            "test.only('slower', async () => {}, 9000);",
            "describe.skip('skipped', () => {}, 8000);",
            "it.concurrent('parallel', async () => {}, 7000);",
            "it.each([1])('each', (n) => {}, 6000);",
            "const cfg = { testTimeout: 4000 };",
        )
        self.put("tests/caps.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/caps.test.js", text,
            ("jest.setTimeout(10000)", "test-cap"), ("vi.setConfig({ testTimeout", "test-cap"),
            ("this.timeout(5000)", "test-cap"), ("it('slow'", "test-cap"),
            ("test.only('slower'", "test-cap"), ("describe.skip('skipped'", "test-cap"),
            ("it.concurrent('parallel'", "test-cap"), ("'each', (n) => {}, 6000", "test-cap"),
            ("const cfg = { testTimeout: 4000 }", "test-cap"),
        ))

    def test_object_timeout_on_a_test_call_is_test_cap_only(self):
        text = src("it('object form', async () => {}, { timeout: 3000 });")
        self.put("tests/object.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/object.test.js", text, ("{ timeout: 3000 }", "test-cap")))

    def test_wait_cap_forms(self):
        text = src(
            "await waitFor(() => ready(), { timeout: 2000 });",
            "execFileSync(cmd, args, { timeout: 5000 });",
            "const signal = AbortSignal.timeout(1000);",
            "const limit = { timeout: budget };",
            # A do-while whose clock bound sits in the closing test, after the traps a scanner must pass.
            'const note = "open /* and // and # in a string";',
            "const doc = `",
            "do { step(); } while (Date.now() - start < 61000);",
            "`;",
            "// do { step(); } while (Date.now() - start < 62000);",
            "/* do { step(); }",
            "   while (Date.now() - start < 63000); */",
            "const el = <p>Don't</p>;",
            "const start = Date.now();",
            "do { await step(); } while (!literal() && Date.now() - start < 60000);",
            "const bound = 60 * 1000;",
            "do { await step(); } while (!named() && Date.now() - start < bound);",
            "do { await step(); } while (!shared() && Date.now() - start < HANG);",
            "do { await step(); } while (!progress() && seen.length < 64);",
        )
        self.put("tests/waits.test.js", text)
        code, out = self.report("--check")
        self.assertEqual(self.rows(out), pinned(
            "tests/waits.test.js", text,
            ("waitFor(() => ready()", "wait-cap"), ("execFileSync(cmd", "wait-cap"),
            ("AbortSignal.timeout(1000)", "wait-cap"),
            ("!literal()", "wait-cap"), ("!named()", "wait-cap"), ("!shared()", "wait-cap"),
        ))
        self.assertEqual(code, 0, "a wait-cap fails --check (exit %d)" % code)


class JsCleanTest(FinderCase):
    def test_patterns_in_comments_and_strings_are_clean(self):
        text = src(
            "// await new Promise((r) => setTimeout(r, 500));",
            "/* setTimeout(r, 500) and expect(Date.now() - t0).toBeLessThan(1) */",
            "const s = 'setTimeout(r, 500)';",
            "const u = \"await sleep(250)\";",
            "const q = \"it('x', async () => {}, 5000)\";",
            "const n = 'this.timeout(5000)';",
            "const v = \"waitFor(() => 1, { timeout: 2000 })\";",
        )
        self.put("tests/clean.test.js", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_zero_delay_and_non_literal_delay_are_clean(self):
        text = src(
            "setTimeout(() => done(), 0);",
            "setTimeout(done, delay);",
            "await sleep(0);",
            "Atomics.wait(view, 0, 0, limit);",
        )
        self.put("tests/zero.test.js", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))

    def test_clock_without_an_assert_is_clean(self):
        text = src(
            "const t0 = Date.now();",
            "console.log(Date.now() - t0);",
            "const label = `at ${Date.now()}`;",
        )
        self.put("tests/log.test.js", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))


class JsTrapsTest(FinderCase):
    def test_comment_openers_and_a_lone_quote_in_strings(self):
        text = src(
            "const u = \"http://a.test/\";",
            "const s = \"/* not a comment\";",
            "const h = \"# not a comment\";",
            "const q = \"<p>Don't</p>\";",
            JS_SLEEP,
        )
        self.put("tests/traps.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/traps.test.js", text, ("setTimeout(r, 500)", "sleep")))

    def test_multi_line_template_holding_a_timer_is_clean(self):
        text = src(
            "const doc = `",
            "await new Promise((r) => setTimeout(r, 100));",
            "`;",
            JS_SLEEP,
        )
        self.put("tests/template.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/template.test.js", text, ("setTimeout(r, 500)", "sleep")))

    def test_lone_quote_in_jsx_text_does_not_hide_the_defect(self):
        for name in ("note.test.jsx", "note.test.tsx"):
            with self.subTest(name=name):
                root = os.path.join(self.tmp.name, name)
                text = src("export const Note = () => <p>Don't stop here</p>;", JS_SLEEP)
                put(root, f"tests/{name}", text)
                proc = run(root, "--json")
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertEqual(self.rows(json.loads(proc.stdout)), pinned(
                    f"tests/{name}", text, ("setTimeout(r, 500)", "sleep")))

    def test_regex_literal_with_a_quote(self):
        text = src("const re = /don't/;", JS_SLEEP)
        self.put("tests/regex.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/regex.test.js", text, ("setTimeout(r, 500)", "sleep")))

    def test_division_then_a_string_with_a_quote(self):
        text = src("const half = total / 2; const s = 'x';", JS_SLEEP)
        self.put("tests/divide.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/divide.test.js", text, ("setTimeout(r, 500)", "sleep")))

    def test_nested_template_parts_with_strings(self):
        text = src('const n = `outer ${ `inner ${ "}" }` } end`;', JS_SLEEP)
        self.put("tests/template_parts.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/template_parts.test.js", text, ("setTimeout(r, 500)", "sleep")))


# ---- Swift: one-pass masker then patterns --------------------------------------------------------

class SwiftCategoriesTest(FinderCase):
    def test_sleep_forms(self):
        text = src(
            "import XCTest",
            "final class WaitTests: XCTestCase {",
            "    func testWaits() async throws {",
            "        " + SWIFT_SLEEP,
            "        sleep(1)",
            "        usleep(500)",
            "        try await Task.sleep(nanoseconds: 1_000)",
            "    }",
            "}",
        )
        self.put("Tests/WaitTests.swift", text)
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertEqual(self.rows(out), pinned(
            "Tests/WaitTests.swift", text,
            ("Thread.sleep(forTimeInterval: 0.5)", "sleep"), ("sleep(1)", "sleep"),
            ("usleep(500)", "sleep"), ("Task.sleep(nanoseconds", "sleep"),
        ))

    def test_elapsed_assert_on_clock_or_tainted_name(self):
        lines = ["import XCTest", "final class TimingTests: XCTestCase {"]
        for i, expr in enumerate(SWIFT_CLOCKS):
            lines += [
                f"    func testClock{i}() {{",
                f"        let t{i} = {expr}",
                f"        XCTAssertLessThan(t{i}, 9)",
                "    }",
            ]
        lines += [
            "    func testElapsed() {",
            "        let start = Date()",
            "        let elapsed = Date().timeIntervalSince(start)",
            "        XCTAssertLessThan(elapsed, 1.0)",
            "        #expect(elapsed < 2)",
            "        print(Date())",
            "    }",
            "}",
        ]
        text = src(*lines)
        self.put("Tests/TimingTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/TimingTests.swift", text,
            *[(f"XCTAssertLessThan(t{i}, 9)", "elapsed-assert") for i in range(len(SWIFT_CLOCKS))],
            ("XCTAssertLessThan(elapsed, 1.0)", "elapsed-assert"),
            ("#expect(elapsed < 2)", "elapsed-assert"),
        ))

    def test_test_cap_forms(self):
        text = src(
            "import XCTest",
            "final class CapTests: XCTestCase {",
            "    override func setUp() {",
            "        executionTimeAllowance = 5",
            "    }",
            "    func testMeasured() {",
            "        measure {",
            "            work()",
            "        }",
            "        measure(metrics: [XCTClockMetric()]) { work() }",
            "    }",
            "    @Test(.timeLimit(.minutes(1)))",
            "    func slow() {}",
            "}",
        )
        self.put("Tests/CapTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/CapTests.swift", text,
            ("executionTimeAllowance = 5", "test-cap"), ("measure {", "test-cap"),
            ("measure(metrics:", "test-cap"), (".timeLimit(", "test-cap"),
        ))

    def test_wait_cap_forms(self):
        text = src(
            "import XCTest",
            "final class WaitCapTests: XCTestCase {",
            "    func testAsync() {",
            "        wait(for: [exp], timeout: 5)",
            "        waitForExpectations(timeout: 3)",
            '        app.buttons["Go"].waitForExistence(timeout: 3)',
            "        XCTWaiter().wait(for: [exp], timeout: 2)",
            "        fulfillment(of: [exp], timeout: 2)",
            "        XCTAssertTrue(ready)",
            "    }",
            # A repeat-while whose clock bound sits in the closing test, after the traps a scanner must pass.
            '    let note = "open /* and // and # in a string"',
            '    let doc = """',
            "    repeat { step() } while Date().timeIntervalSince(start) < 61",
            '    """',
            "    // repeat { step() } while Date().timeIntervalSince(start) < 62",
            "    /* repeat { step() }",
            "       while Date().timeIntervalSince(start) < 63 */",
            '    let lone = "don\'t"',
            "    func testClosingBound() async {",
            "        let started = ProcessInfo.processInfo.systemUptime",
            "        repeat {",
            "            await step()",
            "        } while !literal && ProcessInfo.processInfo.systemUptime - started < 60",
            "        let bound = 60.0",
            "        repeat { await step() } while !named && ProcessInfo.processInfo.systemUptime - started < bound",
            "        repeat { await step() } while !shared && ProcessInfo.processInfo.systemUptime - started < UIWait.hang",
            "        repeat { await step() } while !progress && seen.count < 64",
            "    }",
            "}",
        )
        self.put("Tests/WaitCapTests.swift", text)
        code, out = self.report("--check")
        self.assertEqual(self.rows(out), pinned(
            "Tests/WaitCapTests.swift", text,
            ("wait(for: [exp], timeout: 5)", "wait-cap"),
            ("waitForExpectations(timeout: 3)", "wait-cap"),
            ("waitForExistence(timeout: 3)", "ui-wait"),
            ("XCTWaiter().wait(for:", "wait-cap"),
            ("fulfillment(of:", "wait-cap"),
            ("!literal &&", "wait-cap"), ("!named &&", "wait-cap"), ("!shared &&", "wait-cap"),
        ))
        self.assertEqual(code, 0, "a wait-cap or a ui-wait fails --check (exit %d)" % code)
        own = {f["line"] for f in out["findings"] if f.get("own_bound")}
        self.assertEqual(own, {lineno(text, needle) for needle in (
            "wait(for: [exp], timeout: 5)", "waitForExpectations(timeout: 3)", "XCTWaiter().wait(for:",
            "fulfillment(of:", "!literal &&", "!named &&")},
            "a file with both an assert and a timeout marks the wrong lines own_bound")


class SwiftCleanTest(FinderCase):
    def test_patterns_in_comments_and_strings_are_clean(self):
        text = src(
            "// Thread.sleep(forTimeInterval: 1) and XCTAssertLessThan(Date(), 1)",
            'let s = "measure { executionTimeAllowance = 5 }"',
            "/* waitForExpectations(timeout: 3) */",
            'let d = "wait(for: [e], timeout: 9)"',
            'let e = "Task.sleep(nanoseconds: 1)"',
            "print(Date())",
        )
        self.put("Tests/CleanTests.swift", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (0, set()))


class SwiftTrapsTest(FinderCase):
    def test_comment_openers_and_a_lone_quote_in_a_comment(self):
        text = src(
            'let u = "http://a.test/"',
            'let s = "/* not a comment"',
            'let h = "# not a comment"',
            "// Don't wait on this line",
            SWIFT_SLEEP,
        )
        self.put("Tests/TrapTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/TrapTests.swift", text, (SWIFT_SLEEP, "sleep")))

    def test_nested_block_comment_hides_its_inner_pattern(self):
        text = src(
            "/* outer /* inner */ Thread.sleep(forTimeInterval: 1)",
            "Thread.sleep(forTimeInterval: 2) */",
            "let x = 1",
            SWIFT_SLEEP,
        )
        self.put("Tests/NestTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/NestTests.swift", text, (SWIFT_SLEEP, "sleep")))

    def test_triple_quote_string_holding_a_pattern(self):
        text = src(
            'let doc = """',
            "Thread.sleep(forTimeInterval: 1)",
            "// a /* opener in the text",
            '"""',
            "let after = 1",
            SWIFT_SLEEP,
        )
        self.put("Tests/MultiTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/MultiTests.swift", text, (SWIFT_SLEEP, "sleep")))

    def test_raw_strings_hold_a_pattern(self):
        text = src(
            r'let raw = #"sleep(1) says "hi""#',
            r'let deeper = ##"Thread.sleep(forTimeInterval: 1) "# still in"##',
            SWIFT_SLEEP,
        )
        self.put("Tests/RawTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/RawTests.swift", text, (SWIFT_SLEEP, "sleep")))

    def test_interpolation_holds_quotes_and_parentheses(self):
        text = src(
            r'let msg = "a \(pick("x)")) b"',
            r'let pct = "\(String("sleep(1)"))"',
            SWIFT_SLEEP,
        )
        self.put("Tests/InterpTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/InterpTests.swift", text, (SWIFT_SLEEP, "sleep")))


# ---- test-file selection ------------------------------------------------------------------------

class SelectionTest(FinderCase):
    def test_python_test_file_names(self):
        scanned = ["test_a.py", "b_test.py", "conftest.py", "tests/helpers.py", "test/helpers.py"]
        skipped = ["app.py", "testsuite/helpers.py", "lib/testing/x.py"]
        for rel in scanned + skipped:
            self.put(rel, PY_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual({f["path"] for f in out["findings"]}, set(scanned))

    def test_js_test_file_names_and_extensions(self):
        scanned = ["app.test.js", "app.spec.ts", "test_helper.js", "test-setup.mjs",
                   "__tests__/a.js", "tests/b.cjs", "test/c.mts"]
        skipped = ["src/app.js", "src/testing.js", "tests/data.json"]
        for rel in scanned + skipped:
            self.put(rel, JS_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual({f["path"] for f in out["findings"]}, set(scanned))

    def test_every_js_extension_is_scanned(self):
        exts = [".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts"]
        for ext in exts:
            self.put(f"tests/case.test{ext}", JS_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual({f["path"] for f in out["findings"]},
                         {f"tests/case.test{ext}" for ext in exts})

    def test_swift_test_file_names(self):
        scanned = ["WaitTests.swift", "WaitTest.swift", "AppTests/Helpers.swift"]
        skipped = ["Sources/App.swift", "Sources/TestSupport.swift"]
        for rel in scanned + skipped:
            self.put(rel, SWIFT_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual({f["path"] for f in out["findings"]}, set(scanned))

    def test_shell_is_read_and_powershell_and_yaml_are_not(self):
        self.put("tests/run.sh", "sleep 1\n")
        self.put("tests/run.ps1", "Start-Sleep 1\n")
        self.put("tests/ci.yml", "sleep 2\n")
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (1, {("tests/run.sh", 1, "sleep")}))

    def test_non_test_files_are_never_read(self):
        self.put("app.py", "def broken(:\n    pass\n")
        self.put("lib/testing/x.py", "def broken(:\n    pass\n")
        self.put("src/app.js", JS_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual((code, out["unread"], out["findings"]), (0, [], []))


class WalkTest(FinderCase):
    def test_build_and_vendor_folders_are_skipped_outside_git(self):
        for name in [".git", "node_modules", ".build", "DerivedData", "venv", ".venv"]:
            self.put(f"{name}/tests/test_skip.py", PY_SLEEP + "\n")
        self.put("tests/test_real.py", PY_SLEEP + "\n")
        code, out = self.report()
        self.assertEqual(self.rows(out), {("tests/test_real.py", 1, "sleep")})

    def test_git_root_lists_tracked_files_only(self):
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.put("tests/test_tracked.py", PY_SLEEP + "\n")
        self.put("tests/test_untracked.py", PY_SLEEP + "\n")
        subprocess.run(["git", "-C", self.root, "add", "tests/test_tracked.py"], check=True)
        code, out = self.report()
        self.assertEqual({f["path"] for f in out["findings"]}, {"tests/test_tracked.py"})


# ---- output ---------------------------------------------------------------------------------------

class OutputTest(FinderCase):
    def test_text_lines_then_summary_last(self):
        text = src(
            "import subprocess",
            "import time",
            "",
            "def test_x(cmd):",
            "    time.sleep(1)",
            "    subprocess.run(cmd, timeout=5)",
        )
        self.put("tests/test_x.py", text)
        proc = run(self.root)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        lines = proc.stdout.splitlines()
        self.assertIn("tests/test_x.py:%d: sleep: time.sleep(1)" % lineno(text, "time.sleep(1)"), lines)
        self.assertIn(
            "tests/test_x.py:%d: wait-cap: subprocess.run(cmd, timeout=5)" % lineno(text, "subprocess.run"),
            lines)
        self.assertEqual(
            lines[-1],
            "2 time-pinned in 1 files (sleep 1, elapsed-assert 0, test-cap 0, wait-cap 1); 0 unread")

    def test_summary_line_for_an_empty_root(self):
        proc = run(self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.splitlines()[-1], SUMMARY_ZERO)

    def test_summary_counts_each_category(self):
        text = src(
            "import time",
            "import pytest",
            "",
            "def test_all(p):",
            "    time.sleep(1)",
            "    t0 = time.monotonic()",
            "    assert time.monotonic() - t0 < 2",
            "",
            "@pytest.mark.timeout(5)",
            "def test_capped(p):",
            "    p.wait(timeout=3)",
        )
        self.put("tests/test_all.py", text)
        proc = run(self.root, "--json")
        out = json.loads(proc.stdout)
        self.assertEqual(out["counts"], {"sleep": 1, "elapsed-assert": 1, "test-cap": 1, "wait-cap": 1})
        proc = run(self.root)
        self.assertEqual(proc.stdout.splitlines()[-1],
                         "4 time-pinned in 1 files (sleep 1, elapsed-assert 1, test-cap 1, wait-cap 1); 0 unread")

    def test_line_text_is_trimmed_and_capped_at_120(self):
        long_line = "    time.sleep(1)  # " + "x" * 200
        self.put("tests/test_long.py", src("import time", "def test_long():", long_line))
        code, out = self.report()
        text = out["findings"][0]["text"]
        self.assertTrue(text.startswith("time.sleep(1)"), text)
        self.assertLessEqual(len(text), 120)
        self.assertEqual(text, text.strip())

    def test_json_shape_and_paths(self):
        self.put("tests/test_ok.py", src("import time", "time.sleep(1)"))
        self.put("tests/test_bad.py", "def broken(:\n    pass\n")
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertEqual(set(out), {"findings", "unread", "counts"})
        finding = out["findings"][0]
        self.assertEqual(set(finding), {"path", "line", "category", "lang", "text"})
        self.assertEqual((finding["path"], finding["line"], finding["text"]),
                         ("tests/test_ok.py", 2, "time.sleep(1)"))
        self.assertEqual(out["unread"][0]["path"], "tests/test_bad.py")
        self.assertEqual(set(out["unread"][0]), {"path", "reason"})
        self.assertEqual(out["counts"], {"sleep": 1, "elapsed-assert": 0, "test-cap": 0, "wait-cap": 0})


# ---- exit codes -----------------------------------------------------------------------------------

class ExitCodeTest(FinderCase):
    def test_exit_0_when_clean(self):
        self.put("tests/test_clean.py", src("import time", "time.monotonic()"))
        code, out = self.report()
        self.assertEqual((code, out["findings"], out["unread"]), (0, [], []))

    def test_exit_2_for_a_missing_root(self):
        proc = run(os.path.join(self.tmp.name, "nowhere"))
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)

    def test_syntax_error_alone_is_unread_and_exits_2(self):
        self.put("tests/test_bad.py", "def broken(:\n    pass\n")
        proc = run(self.root)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        unread = [line for line in proc.stdout.splitlines() if line.startswith("UNREAD tests/test_bad.py: ")]
        self.assertEqual(len(unread), 1, proc.stdout)
        self.assertTrue(proc.stdout.splitlines()[-1].endswith("; 1 unread"), proc.stdout)
        proc = run(self.root, "--json")
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["findings"], [])
        self.assertEqual(out["unread"][0]["path"], "tests/test_bad.py")
        self.assertTrue(out["unread"][0]["reason"])

    def test_findings_with_an_unread_file_exit_1_and_still_list_it(self):
        self.put("tests/test_ok.py", PY_SLEEP + "\n")
        self.put("tests/test_bad.py", "def broken(:\n    pass\n")
        proc = run(self.root)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("UNREAD tests/test_bad.py: ", proc.stdout)


# ---- a poll interval in a loop that waits on a condition with a cap is a hang guard (P5) ------

POLL_PATH = "tests/test_poll.py"


class PollLoopTest(FinderCase):
    """A sleep in a loop that waits on a condition with a cap is a wait-cap: listed, never counted. A sleep
    with no condition, or with no cap, is a fixed wait and stays sleep. Each case pins the sleep line, not
    the loop line."""

    def listed(self, text, needle, *extra):
        """The categories the finder gives the sleep line, and the exit code. Scope first (P7): the fixture is
        read and the line has a finding at all."""
        self.put(POLL_PATH, text)
        code, out = self.report(*extra)
        line = lineno(text, needle)
        cats = {cat for path, ln, cat in self.rows(out) if ln == line}
        self.assertTrue(cats, "scope: the sleep at line %d is not listed at all" % line)
        return code, cats

    def assert_wait_cap(self, text, needle):
        # The default run exits 1 on any listed row. A wait-cap is a hang guard, so --check, which fails only
        # on a sleep, an elapsed-assert or an unread file, is the route that must exit 0 for it.
        code, cats = self.listed(text, needle, "--check")
        self.assertEqual(cats, {"wait-cap"},
                         "the poll interval is listed as %s, not wait-cap (a hang guard)" % sorted(cats))
        self.assertEqual(code, 0, "a poll interval listed as wait-cap fails --check (exit %d)" % code)

    def assert_sleep(self, text, needle):
        _, cats = self.listed(text, needle)
        self.assertEqual(cats, {"sleep"}, "the fixed wait is listed as %s, not sleep" % sorted(cats))

    # The real shapes. Each names the site it copies, so the next reader can find it.

    def test_deadline_in_the_while_test_and_an_if_return_in_the_body(self):
        # janitor/test_sweep.py, _wait_for_pidport_file and _read_when_ready
        text = src(
            "import os",
            "import time",
            "",
            "def wait_for_file(path, timeout=10.0):",
            "    deadline = time.time() + timeout",
            "    while time.time() < deadline:",
            "        if os.path.exists(path) and os.path.getsize(path) > 0:",
            "            return path",
            "        time.sleep(0.05)",
            "    raise AssertionError('never written: %r' % path)",
        )
        self.assert_wait_cap(text, "time.sleep(0.05)")

    def test_deadline_and_a_condition_in_the_while_test_with_monotonic_and_a_multi_line_test(self):
        # janitor/test_sweep.py, the trash-folder wait
        text = src(
            "import time",
            "",
            "def wait_for_trash_gone(names, is_trash):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline and any(",
            "            is_trash(n) for n in names()):",
            "        time.sleep(0.2)",
            "    return not any(is_trash(n) for n in names())",
        )
        self.assert_wait_cap(text, "time.sleep(0.2)")

    def test_deadline_and_a_condition_in_the_while_test_with_time_time(self):
        # janitor/test_sweep.py, the reap wait
        text = src(
            "import time",
            "",
            "def wait_for_reap(pid_alive, pid):",
            "    deadline = time.time() + 5",
            "    while time.time() < deadline and pid_alive(pid):",
            "        time.sleep(0.2)",
            "    return not pid_alive(pid)",
        )
        self.assert_wait_cap(text, "time.sleep(0.2)")

    def test_a_negated_condition_and_a_stop_name_in_the_while_test(self):
        # merge/test_merge.py, the held-call wait (the loop only)
        text = src(
            "import os",
            "import time",
            "",
            "def wait_for_marker(marker):",
            "    stop = time.time() + 60",
            "    while not os.path.exists(marker) and time.time() < stop:",
            "        time.sleep(0.05)",
            "    return os.path.exists(marker)",
        )
        self.assert_wait_cap(text, "time.sleep(0.05)")

    def test_three_terms_in_the_while_test(self):
        # merge/test_lane_lint.py, the lint-start wait
        text = src(
            "import time",
            "",
            "def wait_for_lint(calls, proc):",
            "    deadline = time.time() + 60",
            "    while not calls() and proc.poll() is None and time.time() < deadline:",
            "        time.sleep(0.05)",
            "    return calls()",
        )
        self.assert_wait_cap(text, "time.sleep(0.05)")

    def test_condition_in_the_while_test_and_the_cap_in_an_if_that_fails(self):
        # janitor/test_sweep.py, the holder start
        text = src(
            "import os",
            "import subprocess",
            "import time",
            "import unittest",
            "",
            "class Holder(unittest.TestCase):",
            "    def start_holder(self, ready):",
            "        holder = subprocess.Popen(['sleep', '30'])",
            "        deadline = time.time() + 30",
            "        while not os.path.exists(ready):",
            "            if holder.poll() is not None or time.time() > deadline:",
            "                self.fail('the holder never took the lock')",
            "            time.sleep(0.02)",
            "        return holder",
        )
        self.assert_wait_cap(text, "time.sleep(0.02)")

    def test_for_range_with_a_direct_condition_that_returns(self):
        # lint/test_sim_lease.py, queue_waiter
        text = src(
            "import time",
            "",
            "class Waiter:",
            "    def queue_waiter(self, status, pid):",
            "        for _ in range(100):",
            "            if mentions(status(), pid):",
            "                return pid",
            "            time.sleep(0.05)",
            "        raise AssertionError('not on the queue')",
        )
        self.assert_wait_cap(text, "time.sleep(0.05)")

    def test_for_range_with_an_assign_before_the_condition_that_returns(self):
        # lint/test_wait_pid.py, the child wait
        text = src(
            "import time",
            "",
            "def wait_for_child(stub, ps_parents):",
            "    for _ in range(100):",
            "        found = [p for p, parent in ps_parents().items() if parent == stub]",
            "        if found:",
            "            return found[0]",
            "        time.sleep(0.05)",
            "    return None",
        )
        self.assert_wait_cap(text, "time.sleep(0.05)")

    def test_for_range_with_a_condition_that_breaks(self):
        text = src(
            "import time",
            "",
            "def wait_for_flag(flag):",
            "    for _ in range(50):",
            "        if flag.is_set():",
            "            break",
            "        time.sleep(0.1)",
            "    return flag.is_set()",
        )
        self.assert_wait_cap(text, "time.sleep(0.1)")

    def test_while_true_with_a_condition_return_and_a_deadline_return(self):
        # hooks/test_stall_watch.py, wait_until
        text = src(
            "import time",
            "",
            "def wait_until(cond, secs):",
            "    deadline = time.monotonic() + secs",
            "    while True:",
            "        if cond():",
            "            return True",
            "        if time.monotonic() >= deadline:",
            "            return False",
            "        time.sleep(0.2)",
        )
        self.assert_wait_cap(text, "time.sleep(0.2)")

    # The controls. Each must stay sleep, and each passes on the old code.

    def test_a_bare_sleep_before_an_assert_stays_sleep(self):
        text = src(
            "import time",
            "import unittest",
            "",
            "class Settle(unittest.TestCase):",
            "    def test_settles(self):",
            "        time.sleep(1)",
            "        self.assertTrue(ready())",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_a_loop_with_no_condition_and_no_cap_stays_sleep(self):
        text = src("import time", "", "def test_forever():", "    while True:", "        time.sleep(1)")
        self.assert_sleep(text, "time.sleep(1)")

    def test_a_condition_with_no_cap_stays_sleep(self):
        text = src(
            "import time",
            "",
            "def wait_ready():",
            "    while not ready():",
            "        time.sleep(0.05)",
            "    return True",
        )
        self.assert_sleep(text, "time.sleep(0.05)")

    def test_an_in_body_condition_with_no_cap_stays_sleep(self):
        text = src(
            "import time",
            "",
            "def wait_ready(ready):",
            "    while True:",
            "        if ready():",
            "            return True",
            "        time.sleep(0.2)",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    def test_a_fixed_count_with_no_condition_stays_sleep(self):
        text = src(
            "import time",
            "",
            "def settle():",
            "    for _ in range(10):",
            "        time.sleep(0.1)",
        )
        self.assert_sleep(text, "time.sleep(0.1)")

    def test_a_deadline_with_no_condition_stays_sleep(self):
        text = src(
            "import time",
            "",
            "def pause(secs):",
            "    deadline = time.monotonic() + secs",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    def test_a_sleep_after_the_loop_stays_sleep(self):
        # merge/test_merge.py, the held call: the sleep follows the loop and its assert
        text = src(
            "import os",
            "import time",
            "",
            "def wait_then_settle(marker, out):",
            "    stop = time.time() + 60",
            "    while not os.path.exists(marker) and time.time() < stop:",
            "        time.sleep(0.05)",
            "    assert os.path.exists(marker), 'the held call never started'",
            "    time.sleep(4)  # a human watching the terminal gets this long before anything is said",
            "    return out.getvalue()",
        )
        self.assert_sleep(text, "time.sleep(4)")

    def test_a_branch_that_does_not_end_the_wait_stays_sleep(self):
        text = src(
            "import time",
            "",
            "def tick_for(secs, cond, log):",
            "    deadline = time.monotonic() + secs",
            "    while time.monotonic() < deadline:",
            "        if cond():",
            "            log.append('seen')",
            "        time.sleep(0.2)",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    def test_a_loop_shape_in_a_comment_or_a_string_stays_sleep(self):
        text = src(
            "import time",
            "",
            "# while time.monotonic() < deadline: a loop named in a comment",
            "NOTE = \"don't wait: for _ in range(100): if ready: break\"",
            "",
            "def test_settles():",
            "    time.sleep(1)",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_a_file_of_only_poll_loops_exits_0_with_the_hang_guards_uncounted(self):
        text = src(
            "import os",
            "import time",
            "",
            "def wait_for_file(path, timeout=10.0):",
            "    deadline = time.time() + timeout",
            "    while time.time() < deadline:",
            "        if os.path.exists(path):",
            "            return path",
            "        time.sleep(0.05)",
            "    return None",
            "",
            "def wait_until(cond, secs):",
            "    deadline = time.monotonic() + secs",
            "    while True:",
            "        if cond():",
            "            return True",
            "        if time.monotonic() >= deadline:",
            "            return False",
            "        time.sleep(0.2)",
            "",
            "def wait_for_flag(flag):",
            "    for _ in range(50):",
            "        if flag.is_set():",
            "            break",
            "        time.sleep(0.1)",
            "    return flag.is_set()",
        )
        self.put(POLL_PATH, text)
        proc = run(self.root, "--check")
        self.assertNotIn("UNREAD", proc.stdout, "scope: the fixture was not read")
        self.assertEqual(proc.returncode, 0,
                         "a file whose only findings are poll-loop hang guards exits %d under --check, not 0"
                         % proc.returncode)
        assert_summary(self, proc.stdout, summary_line(0, 0, hang_guards=4))

    # A raise or a fail in an if caps the loop. It does not end the wait, so the loop has no condition.

    def test_for_range_with_an_if_that_raises_is_a_cap_not_a_condition(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        if proc.poll() is not None:",
            "            raise RuntimeError('the child exited')",
            "    return ready()",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_while_deadline_with_an_if_that_raises_is_a_cap_not_a_condition(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
            "        if proc.poll() is not None:",
            "            raise RuntimeError('the child exited')",
            "    return ready()",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    def test_for_range_with_an_if_that_self_fails_is_a_cap_not_a_condition(self):
        text = src(
            "import time",
            "import unittest",
            "",
            "class Child(unittest.TestCase):",
            "    def wait_for_ready(self, proc, ready):",
            "        for _ in range(3):",
            "            time.sleep(1)",
            "            if proc.poll() is not None:",
            "                self.fail('the child exited')",
            "        self.assertTrue(ready())",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_while_deadline_with_an_if_that_calls_fail_is_a_cap_not_a_condition(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
            "        if proc.poll() is not None:",
            "            fail('the child exited')",
            "    return ready()",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    # The controls for the raise and fail cases: the same loops with a break or a return stay wait-cap.

    def test_control_for_range_with_an_if_that_breaks_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        if proc.poll() is not None:",
            "            break",
            "    return ready()",
        )
        self.assert_wait_cap(text, "time.sleep(1)")

    def test_control_for_range_with_an_if_that_returns_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        if proc.poll() is not None:",
            "            return None",
            "    return ready()",
        )
        self.assert_wait_cap(text, "time.sleep(1)")

    def test_control_while_deadline_with_an_if_that_breaks_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(proc, ready):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
            "        if proc.poll() is not None:",
            "            break",
            "    return ready()",
        )
        self.assert_wait_cap(text, "time.sleep(0.2)")

    # A break in an inner loop leaves that loop, not the outer one. A fixed window that decides the verdict
    # is a sleep too.

    def test_a_break_in_an_inner_loop_does_not_end_the_outer_wait(self):
        text = src(
            "import time",
            "",
            "def settle(flags, xs):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        if flags.on:",
            "            for x in xs:",
            "                break",
            "    return True",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_control_a_break_in_the_if_itself_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def settle(flags, xs):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        if flags.on:",
            "            break",
            "    return True",
        )
        self.assert_wait_cap(text, "time.sleep(1)")

    def test_a_fixed_window_that_decides_the_verdict_stays_sleep(self):
        # janitor/test_session_end_sweep.py, assert_heartbeat_stops: the 1 s window is the verdict
        text = src(
            "import time",
            "",
            "def assert_heartbeat_stops(case, read_beat, path):",
            "    last = read_beat(path)",
            "    deadline = time.time() + 10",
            "    while True:",
            "        time.sleep(1.0)",
            "        now = read_beat(path)",
            "        if now == last:",
            "            return",
            "        if time.time() > deadline:",
            "            case.fail('the heartbeat still moves')",
            "        last = now",
        )
        self.assert_sleep(text, "time.sleep(1.0)")

    # An if break inside an inner loop leaves that inner loop, so the outer wait has no condition there. An if
    # return inside an inner loop ends the function, so it is the wait's end and stays a condition (the controls).

    def test_an_if_break_in_an_inner_loop_does_not_end_the_outer_range_wait(self):
        text = src(
            "import time",
            "",
            "def settle(xs):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        for x in xs:",
            "            if x.ready:",
            "                break",
            "    return True",
        )
        self.assert_sleep(text, "time.sleep(1)")

    def test_an_if_break_in_an_inner_loop_does_not_end_the_outer_deadline_wait(self):
        text = src(
            "import time",
            "",
            "def settle(xs):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
            "        for x in xs:",
            "            if x.ready:",
            "                break",
            "    return True",
        )
        self.assert_sleep(text, "time.sleep(0.2)")

    def test_control_an_if_return_in_an_inner_loop_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(xs):",
            "    for _ in range(3):",
            "        time.sleep(1)",
            "        for x in xs:",
            "            if x.ready:",
            "                return x",
            "    return None",
        )
        self.assert_wait_cap(text, "time.sleep(1)")

    def test_control_deadline_while_an_if_return_in_an_inner_loop_stays_wait_cap(self):
        text = src(
            "import time",
            "",
            "def wait_for_ready(xs):",
            "    deadline = time.monotonic() + 10",
            "    while time.monotonic() < deadline:",
            "        time.sleep(0.2)",
            "        for x in xs:",
            "            if x.ready:",
            "                return x",
            "    return None",
        )
        self.assert_wait_cap(text, "time.sleep(0.2)")

    # Known limit: the finder lists this real poll as sleep. In a while True, a deadline that only fails is a
    # fixed window, not a cap (is_hang_guard_poll). The pin fails if the row moves, so the move is seen.

    def test_known_limit_while_true_with_a_failing_deadline_reads_sleep(self):
        text = src(
            "import time",
            "",
            "def wait_until_ready(cond, deadline_at):",
            "    while True:",
            "        if cond():",
            "            break",
            "        if time.monotonic() > deadline_at:",
            "            fail('the poll timed out')",
            "        time.sleep(0.05)",
            "    return True",
        )
        _, cats = self.listed(text, "time.sleep(0.05)")
        self.assertEqual(cats, {"sleep"},
                         "known limit (a real poll the finder lists as sleep): this while True poll with a failing "
                         "deadline now reads %s, not sleep; moving it is a decision to record" % sorted(cats))

    def test_heartbeat_spelling_with_the_deadline_in_the_while_test_is_wait_cap(self):
        # The fixed window above with its deadline moved into the while test. The deadline is a cap, and the
        # return is the wait's end, so this is a hang guard.
        text = src(
            "import time",
            "",
            "def assert_heartbeat_stops(case, read_beat, path):",
            "    last = read_beat(path)",
            "    deadline = time.time() + 10",
            "    while time.time() < deadline:",
            "        time.sleep(1.0)",
            "        now = read_beat(path)",
            "        if now == last:",
            "            return",
            "        last = now",
            "    case.fail('the heartbeat still moves')",
        )
        code, cats = self.listed(text, "time.sleep(1.0)", "--check")
        self.assertEqual(cats, {"wait-cap"},
                         "the heartbeat spelling with the deadline in the while test is listed as %s, not wait-cap"
                         % sorted(cats))
        self.assertEqual(code, 0, "the heartbeat spelling is wait-cap and fails --check (exit %d)" % code)


# ---- helper taint, assert arguments, a Playwright wait, an unlistable folder --------------

class HelperTaintTest(FinderCase):
    def test_js_helper_that_reads_a_clock_taints_neither_name_nor_result(self):
        text = src(
            "const until = async (c) => { const s = Date.now(); while (!c() && Date.now() - s < 1000) {} return c(); };",
            "expect(await until(f)).toBe(true);",
        )
        self.put("tests/until.test.js", text)
        code, out = self.report()
        hit = {line for path, line, cat in self.rows(out) if cat == "elapsed-assert"}
        self.assertNotIn(lineno(text, "expect(await until(f))"), hit)

    def test_swift_closure_that_reads_a_clock_taints_neither_name_nor_result(self):
        text = src(
            "import XCTest",
            "final class HelperTests: XCTestCase {",
            "    func testClosure() {",
            "        let h = { () -> Double in let t = Date(); return 1 }",
            "        XCTAssertEqual(h(), 1)",
            "    }",
            "}",
        )
        self.put("Tests/HelperTests.swift", text)
        code, out = self.report()
        hit = {line for path, line, cat in self.rows(out) if cat == "elapsed-assert"}
        self.assertNotIn(lineno(text, "XCTAssertEqual(h(), 1)"), hit)


class AssertArgumentTest(FinderCase):
    def test_python_clock_in_assert_message_or_input_is_clean(self):
        text = src(
            "import time",
            "import unittest",
            "",
            "class MsgTest(unittest.TestCase):",
            "    def test_msg(self):",
            '        self.assertTrue(x, f"{time.time()}")',
            "        self.assertEqual(sweep(now=time.time()), [])",
            "        t0 = time.monotonic()",
            "        assert time.monotonic() - t0 < 1",
        )
        self.put("tests/test_msg.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_msg.py", text, ("assert time.monotonic() - t0 < 1", "elapsed-assert")))

    def test_js_clock_in_assert_message_or_input_is_clean(self):
        text = src(
            "assert.ok(x, `at ${Date.now()}`);",
            "expect(run(Date.now())).toEqual([]);",
            "const s = Date.now();",
            "expect(Date.now() - s).toBeLessThan(150);",
        )
        self.put("tests/msg.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/msg.test.js", text, ("expect(Date.now() - s)", "elapsed-assert")))


class WaitForTimeoutTest(FinderCase):
    def test_playwright_wait_for_timeout_is_a_sleep(self):
        text = src(
            "import { test } from '@playwright/test';",
            "test('waits', async ({ page }) => {",
            "  await page.waitForTimeout(500);",
            "});",
        )
        self.put("tests/page.spec.ts", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/page.spec.ts", text, ("page.waitForTimeout(500)", "sleep")))


class UnlistableFolderTest(FinderCase):
    def test_unlistable_folder_is_unread_and_exits_2(self):
        self.put("locked/tests/test_hidden.py", PY_SLEEP + "\n")
        locked = os.path.join(self.root, "locked")
        os.chmod(locked, 0)
        try:
            if os.access(locked, os.R_OK | os.X_OK):
                # Root reads a mode-000 folder, so no permission can make the walk fail here.
                self.skipTest("folder stays readable (running as root); unlisting is not testable")
            proc = run(self.root)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            unread = [line for line in proc.stdout.splitlines() if line.startswith("UNREAD ") and "locked" in line]
            self.assertTrue(unread, proc.stdout + proc.stderr)
        finally:
            os.chmod(locked, 0o755)


# ---- a duration through a call, a function that returns one, and typed helpers ----------

def elapsed_lines(out):
    return {line for path, line, cat in out_rows(out) if cat == "elapsed-assert"}


def out_rows(out):
    return {(f["path"], f["line"], f["category"]) for f in out["findings"]}


class DurationThroughCallTest(FinderCase):
    def test_swift_duration_operand_inside_a_helper_call_is_flagged(self):
        text = src(
            "import XCTest",
            "final class TraceTests: XCTestCase {",
            "    func testLaunch() {",
            "        let start = Date()",
            "        let end = Date()",
            '        XCTAssertLessThanOrEqual(LaunchTrace.ms(end - start), 140, "x")',
            "    }",
            "}",
        )
        self.put("Tests/TraceTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/TraceTests.swift", text,
            ('XCTAssertLessThanOrEqual(LaunchTrace.ms(end - start)', "elapsed-assert")))

    def test_swift_interval_and_duration_inside_a_call_are_flagged(self):
        text = src(
            "import XCTest",
            "final class SpanTests: XCTestCase {",
            "    func testSpans() {",
            "        let start = ContinuousClock.now",
            "        let end = ContinuousClock.now",
            "        XCTAssertLessThan(LaunchTrace.ms(end.timeIntervalSince(start)), 9)",
            "        XCTAssertLessThan(LaunchTrace.ms(start.duration(to: end)), 9)",
            "    }",
            "}",
        )
        self.put("Tests/SpanTests.swift", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "Tests/SpanTests.swift", text,
            ("XCTAssertLessThan(LaunchTrace.ms(end.timeIntervalSince", "elapsed-assert"),
            ("XCTAssertLessThan(LaunchTrace.ms(start.duration(to: end))", "elapsed-assert")))

    def test_js_duration_inside_a_helper_call_is_flagged(self):
        text = src(
            "const t0 = Date.now();",
            "expect(toMs(Date.now() - t0)).toBeLessThan(100);",
        )
        self.put("tests/span.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/span.test.js", text,
            ("expect(toMs(Date.now() - t0))", "elapsed-assert")))

    def test_python_duration_inside_a_helper_call_is_flagged(self):
        text = src(
            "import time",
            "",
            "def test_latency():",
            "    t0 = time.time()",
            "    assert to_ms(time.time() - t0) < 100",
        )
        self.put("tests/test_latency.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_latency.py", text,
            ("assert to_ms(time.time() - t0) < 100", "elapsed-assert")))

    def test_js_function_whose_return_reads_a_clock_taints_its_call(self):
        text = src(
            "const time = async (q) => { const from = performance.now(); await run(q); return performance.now() - from; };",
            "assert.ok(await time(sql) <= 250);",
        )
        self.put("tests/time.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/time.test.js", text,
            ("assert.ok(await time(sql) <= 250);", "elapsed-assert")))

    def test_js_clock_alias_is_flagged(self):
        text = src(
            "const now = () => performance.now();",
            "const t0 = now();",
            "expect(now() - t0).toBeLessThan(100);",
        )
        self.put("tests/alias.test.js", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/alias.test.js", text,
            ("expect(now() - t0)", "elapsed-assert")))


class TypedHelperCleanTest(FinderCase):
    def test_typed_wait_helpers_taint_neither_name_nor_result(self):
        text = src(
            "const until = async (fn: () => boolean): Promise<boolean> => { const t0 = Date.now(); while (!fn() && Date.now() - t0 < 1000) {} return fn(); };",
            "expect(await until(f)).toBe(true);",
            "const untilT = async <T>(fn: () => T) => { const t0 = Date.now(); while (!fn() && Date.now() - t0 < 1000) {} return fn(); };",
            "expect(await untilT(f)).toBe(true);",
            "const ms0 = () => 1000;",
            "const untilMs = async (fn, ms = ms0()) => { const t0 = Date.now(); while (!fn() && Date.now() - t0 < ms) {} return fn(); };",
            "expect(await untilMs(f)).toBe(true);",
        )
        self.put("tests/until.test.ts", text)
        code, out = self.report()
        hit = elapsed_lines(out)
        for needle in ("expect(await until(f))", "expect(await untilT(f))", "expect(await untilMs(f))"):
            self.assertNotIn(lineno(text, needle), hit, needle)


# ---- the keep marker: `# time-pinned-ok: <reason>` (Python), `// time-pinned-ok: <reason>` (JS, TS, Swift) ----
# A comment on a finding's own line keeps it out of the list for sleep, test-cap and wait-cap: the hang guards
# and poll sleeps that owner item 345 (13:00 CST, Nov 7) allows. An elapsed-assert stays listed under a marker.
# A blank reason keeps nothing. The red cases fail on their marked line. Each control stays green on the old code.
# Each case has an unmarked sibling that must still list, so a failure names the marker, not a broken read.

MIXED_KEPT = src(
    "import time",
    "",
    "def test_mixed(p):",
    "    time.sleep(1)  # time-pinned-ok: poll gap",
    "    t0 = time.monotonic()",
    "    assert time.monotonic() - t0 < 2  # time-pinned-ok: budget checked in a manual run",
    "    p.wait(timeout=3)  # time-pinned-ok: child exits fast",
    "    time.sleep(4)",
)


class KeepMarkerPythonTest(FinderCase):
    def test_sleep_with_marker_and_reason_is_kept(self):
        text = src(
            "import time",
            "",
            "def test_wait():",
            "    time.sleep(1)  # time-pinned-ok: poll gap of a condition wait",
            "    time.sleep(2)",
        )
        self.put("tests/test_kept_sleep.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_kept_sleep.py", text, ("time.sleep(2)", "sleep")),
            "a sleep with a marker and a reason still lists")

    def test_elapsed_assert_with_marker_and_reason_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_budget():",
            "    t0 = time.monotonic()",
            "    assert time.monotonic() - t0 < 1  # time-pinned-ok: budget read in a manual run",
            "    assert time.monotonic() - t0 < 2",
        )
        path = "tests/test_kept_elapsed.py"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        rows = self.rows(out)
        self.assertIn((path, lineno(text, "t0 < 2"), "elapsed-assert"), rows,
                      "the unmarked elapsed-assert is not listed")
        self.assertIn((path, lineno(text, "t0 < 1"), "elapsed-assert"), rows,
                      "a marked elapsed-assert is kept, but the marker keeps only hang guards and poll sleeps")
        self.assertEqual(rows, pinned(path, text, ("t0 < 1", "elapsed-assert"), ("t0 < 2", "elapsed-assert")))

    def test_wait_cap_with_marker_and_reason_is_kept(self):
        text = src(
            "def test_waits(p, q):",
            "    p.wait(timeout=3)  # time-pinned-ok: child exits within a second",
            "    q.get(timeout=1)",
        )
        self.put("tests/test_kept_wait.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_kept_wait.py", text, ("q.get(timeout=1)", "wait-cap")),
            "a wait-cap with a marker and a reason still lists")

    def test_reason_with_a_quote_and_a_hash_is_kept(self):
        text = src(
            "import time",
            "",
            "def test_wait():",
            "    time.sleep(1)  # time-pinned-ok: don't wait on load # see http://a.test/",
            "    time.sleep(2)",
        )
        self.put("tests/test_reason_text.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_reason_text.py", text, ("time.sleep(2)", "sleep")),
            "a marker whose reason holds a quote or a hash still lists")

    def test_hash_in_a_string_before_a_real_marker_is_kept(self):
        text = src(
            "import time",
            "",
            "def test_tag():",
            '    tag = "a # b"; time.sleep(2)  # time-pinned-ok: real reason',
            "    time.sleep(3)",
        )
        self.put("tests/test_hash_string.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_hash_string.py", text, ("time.sleep(3)", "sleep")),
            "a sleep whose real marker follows a hash in a string still lists")

    def test_real_poll_sleep_is_kept(self):
        text = src(
            "import subprocess",
            "import time",
            "",
            "def stranded_pid(pid):",
            "    answer = subprocess.run(['sh', '-c', 'true'], timeout=20)",
            "    for _ in range(100):",
            "        ppid, pgid = subprocess.run(['ps', '-o', 'ppid=,pgid=', '-p', str(pid)], capture_output=True, text=True, timeout=5).stdout.split()",
            "        if ppid != '1':",
            "            return None",
            "        if pgid == str(pid):",
            "            return pid",
            "        time.sleep(0.05)  # time-pinned-ok: poll gap of a condition wait: ends when the pgid reads back, "
            "not on elapsed time",
            "    return None",
            "",
            "def free_text_poll(pid):",
            "    for _ in range(100):",
            "        time.sleep(0.1)  # poll gap of a condition wait: ends when the pgid reads back, not on elapsed time",
            "    return None",
        )
        self.put("tests/guard/s05163-kill.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/guard/s05163-kill.py", text,
            ("timeout=20", "wait-cap"), ("timeout=5)", "wait-cap"), ("time.sleep(0.1)", "sleep")),
            "the kept poll sleep still lists")


class KeepMarkerPythonControlTest(FinderCase):
    def test_empty_or_blank_reason_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_x():",
            "    time.sleep(1)  # time-pinned-ok:",
            "    time.sleep(2)  # time-pinned-ok:    ",
            "    time.sleep(3)",
        )
        self.put("tests/test_blank_reason.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_blank_reason.py", text,
            ("time.sleep(1)", "sleep"), ("time.sleep(2)", "sleep"), ("time.sleep(3)", "sleep")),
            "a marker with a blank reason is kept")

    def test_marker_on_another_line_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_x():",
            "    # time-pinned-ok: the reason is on the line above",
            "    time.sleep(1)",
            "    time.sleep(2)",
            "    # time-pinned-ok: the reason is on the line below",
        )
        self.put("tests/test_other_line.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_other_line.py", text, ("time.sleep(1)", "sleep"), ("time.sleep(2)", "sleep")),
            "a marker on another line keeps the sleep")

    def test_marker_text_in_a_string_on_the_sleep_line_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_x():",
            '    note = "# time-pinned-ok: a reason"; time.sleep(1)',
            "    time.sleep(2)",
        )
        self.put("tests/test_string_marker.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_string_marker.py", text, ("time.sleep(1)", "sleep"), ("time.sleep(2)", "sleep")),
            "a marker inside a string is read as a comment")

    def test_marker_in_a_triple_quoted_string_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_doc():",
            '    doc = """first',
            '# time-pinned-ok: reason"""; time.sleep(1)',
            "    time.sleep(2)",
        )
        self.put("tests/test_triple_marker.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_triple_marker.py", text, ("time.sleep(1)", "sleep"), ("time.sleep(2)", "sleep")),
            "a marker inside a triple-quoted string is read as a comment")

    def test_marker_in_a_string_opened_on_the_sleep_line_still_lists(self):
        text = src(
            "import time",
            "",
            "def test_doc():",
            '    time.sleep(1); doc = """first',
            "# time-pinned-ok: reason",
            '"""',
            "    time.sleep(2)",
        )
        self.put("tests/test_opener_marker.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_opener_marker.py", text, ("time.sleep(1)", "sleep"), ("time.sleep(2)", "sleep")),
            "a marker in a string keeps the sleep on the line where the string opens")


class KeepMarkerTestCapTest(FinderCase):
    def test_marked_test_cap_is_kept_and_counted(self):
        text = src(
            "import time",
            "import pytest",
            "",
            "pytestmark = pytest.mark.timeout(10)  # time-pinned-ok: suite runs under a fixed budget",
            "",
            "def test_x():",
            "    time.sleep(1)",
        )
        path = "tests/test_kept_cap.py"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(path, text, ("time.sleep(1)", "sleep")),
                         "a test-cap with a marker and a reason still lists")
        proc = run(self.root)
        last = proc.stdout.splitlines()[-1]
        self.assertTrue(last.startswith("1 time-pinned in 1 files (sleep 1, elapsed-assert 0, test-cap 0, wait-cap 0)"),
                        "the summary counts a kept test-cap: " + last)
        self.assertIn("kept 1", last, "the summary does not count the kept test-cap")

    def test_marked_sleep_and_marked_test_cap_both_stay_kept(self):
        text = src(
            "import time",
            "import pytest",
            "",
            "pytestmark = pytest.mark.timeout(10)  # time-pinned-ok: hang guard for the whole file",
            "",
            "def test_wait():",
            "    time.sleep(1)  # time-pinned-ok: poll gap of a condition wait",
        )
        self.put("tests/test_kept_both.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), set(), "a marked sleep or a marked test-cap is listed")
        proc = run(self.root)
        last = proc.stdout.splitlines()[-1]
        self.assertIn("kept 2", last, "the summary does not count both kept findings: " + last)

    def test_unmarked_test_cap_still_lists(self):
        text = src(
            "import time",
            "import pytest",
            "",
            "pytestmark = pytest.mark.timeout(10)",
            "",
            "def test_x():",
            "    time.sleep(1)",
        )
        path = "tests/test_unkept_cap.py"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            path, text, ("pytestmark = pytest.mark.timeout(10)", "test-cap"), ("time.sleep(1)", "sleep")),
            "an unmarked test-cap no longer lists")


class KeepMarkerJsTest(FinderCase):
    def test_sleep_after_settimeout_or_sleep_with_marker_is_kept(self):
        text = src(
            "test('waits', async () => {",
            "  await new Promise((r) => setTimeout(r, 500)); // time-pinned-ok: poll gap of a condition wait",
            "  await sleep(250); // time-pinned-ok: fixed gap for a manual repro",
            "  await sleep(100);",
            "});",
        )
        self.put("tests/waits.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/waits.test.js", text, ("await sleep(100)", "sleep")),
            "a setTimeout or sleep with a marker and a reason still lists")

    def test_elapsed_assert_with_marker_and_reason_still_lists(self):
        text = src(
            "const t0 = Date.now();",
            "expect(Date.now() - t0).toBeLessThan(100); // time-pinned-ok: budget checked in a manual run",
            "expect(Date.now() - t0).toBeLessThan(200);",
        )
        path = "tests/timing.test.js"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        rows = self.rows(out)
        self.assertIn((path, lineno(text, "toBeLessThan(200)"), "elapsed-assert"), rows,
                      "the unmarked elapsed-assert is not listed")
        self.assertIn((path, lineno(text, "toBeLessThan(100)"), "elapsed-assert"), rows,
                      "a marked elapsed-assert is kept, but the marker keeps only hang guards and poll sleeps")
        self.assertEqual(rows, pinned(path, text, ("toBeLessThan(100)", "elapsed-assert"),
                                      ("toBeLessThan(200)", "elapsed-assert")))

    def test_wait_cap_with_marker_and_reason_is_kept(self):
        text = src(
            "await waitFor(() => ready(), { timeout: 2000 });",
            "execFileSync(cmd, args, { timeout: 5000 }); // time-pinned-ok: child exits within a second",
        )
        self.put("tests/caps.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/caps.test.js", text, ("timeout: 2000", "wait-cap")),
            "a wait-cap with a marker and a reason still lists")

    def test_slashes_in_a_string_before_a_real_marker_is_kept(self):
        text = src(
            'const u = "http://a.test/"; await sleep(300); // time-pinned-ok: real reason',
            "await sleep(400);",
        )
        self.put("tests/slash_string.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/slash_string.test.js", text, ("await sleep(400)", "sleep")),
            "a sleep whose real marker follows a // in a string still lists")

    def test_lone_quote_in_jsx_text_does_not_hide_a_real_marker(self):
        text = src(
            "export const Note = () => <p>Don't stop; await sleep(250); // time-pinned-ok: real reason",
            "export const Other = () => <p>It's</p>; await sleep(100);",
        )
        self.put("tests/note.test.tsx", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/note.test.tsx", text, ("await sleep(100)", "sleep")),
            "a lone quote in JSX text hides a real marker, or the sleep after it still lists")


class KeepMarkerJsControlTest(FinderCase):
    def test_empty_or_blank_reason_still_lists(self):
        text = src(
            "test('x', async () => {",
            "  await sleep(250); // time-pinned-ok:",
            "  await sleep(100); // time-pinned-ok:   ",
            "  await sleep(300);",
            "});",
        )
        self.put("tests/blank.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/blank.test.js", text,
            ("await sleep(250)", "sleep"), ("await sleep(100)", "sleep"), ("await sleep(300)", "sleep")),
            "a marker with a blank reason is kept")

    def test_marker_text_in_a_string_after_the_call_still_lists(self):
        text = src(
            'await sleep(250); const note = "// time-pinned-ok: a reason";',
            "await sleep(100);",
        )
        self.put("tests/string_marker.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/string_marker.test.js", text, ("await sleep(250)", "sleep"), ("await sleep(100)", "sleep")),
            "a marker inside a string is read as a comment")

    def test_marker_in_a_multi_line_template_still_lists(self):
        text = src(
            "const doc = `first line",
            "// time-pinned-ok: reason`; await sleep(100);",
            "await sleep(300);",
        )
        self.put("tests/template_marker.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/template_marker.test.js", text, ("await sleep(100)", "sleep"), ("await sleep(300)", "sleep")),
            "a marker inside a multi-line template is read as a comment")

    def test_marker_in_a_block_comment_still_lists(self):
        text = src(
            "await sleep(250); /* time-pinned-ok: reason */",
            "await sleep(100);",
        )
        self.put("tests/block.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/block.test.js", text, ("await sleep(250)", "sleep"), ("await sleep(100)", "sleep")),
            "a marker in a block comment is read as a keep marker")

    def test_marker_in_a_regex_literal_still_lists(self):
        text = src(
            "const re = /time-pinned-ok: reason/; await sleep(250);",
            "await sleep(100);",
        )
        self.put("tests/regex.test.js", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/regex.test.js", text, ("await sleep(250)", "sleep"), ("await sleep(100)", "sleep")),
            "a marker in a regex literal is read as a keep marker")


class KeepMarkerSwiftTest(FinderCase):
    def test_sleep_with_marker_and_reason_is_kept(self):
        text = src(
            "import XCTest",
            "final class KeptWaitTests: XCTestCase {",
            "    func testWaits() {",
            "        Thread.sleep(forTimeInterval: 0.7) // time-pinned-ok: poll gap of a condition wait",
            "        Thread.sleep(forTimeInterval: 0.5)",
            "    }",
            "}",
        )
        self.put("Tests/KeptWaitTests.swift", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "Tests/KeptWaitTests.swift", text, ("forTimeInterval: 0.5)", "sleep")),
            "a sleep with a marker and a reason still lists")

    def test_elapsed_assert_with_marker_and_reason_still_lists(self):
        text = src(
            "import XCTest",
            "final class KeptTimingTests: XCTestCase {",
            "    func testElapsed() {",
            "        let start = Date()",
            "        let elapsed = Date().timeIntervalSince(start)",
            "        XCTAssertLessThan(elapsed, 1.0) // time-pinned-ok: budget checked in a manual run",
            "        XCTAssertLessThan(elapsed, 2.0)",
            "    }",
            "}",
        )
        path = "Tests/KeptTimingTests.swift"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        rows = self.rows(out)
        self.assertIn((path, lineno(text, "XCTAssertLessThan(elapsed, 2.0)"), "elapsed-assert"), rows,
                      "the unmarked elapsed-assert is not listed")
        self.assertIn((path, lineno(text, "XCTAssertLessThan(elapsed, 1.0)"), "elapsed-assert"), rows,
                      "a marked elapsed-assert is kept, but the marker keeps only hang guards and poll sleeps")
        self.assertEqual(rows, pinned(path, text, ("XCTAssertLessThan(elapsed, 1.0)", "elapsed-assert"),
                                      ("XCTAssertLessThan(elapsed, 2.0)", "elapsed-assert")))

    def test_wait_cap_with_marker_and_reason_is_kept(self):
        text = src(
            "import XCTest",
            "final class KeptWaitCapTests: XCTestCase {",
            "    func testAsync() {",
            "        waitForExpectations(timeout: 3) // time-pinned-ok: expectation fulfils in the same run",
            "        wait(for: [exp], timeout: 2)",
            "    }",
            "}",
        )
        self.put("Tests/KeptWaitCapTests.swift", text)
        ui = src(
            "let app = XCUIApplication()",
            "wait(for: [a], timeout: 2) // time-pinned-ok: an outside device answers",
            "wait(for: [b], timeout: 2)",
        )
        self.put("AppUITests/KeptTests.swift", ui)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "Tests/KeptWaitCapTests.swift", text, ("wait(for: [exp], timeout: 2)", "wait-cap"))
            | pinned("AppUITests/KeptTests.swift", ui, ("[b]", "ui-wait")),
            "a wait-cap or a ui-wait with a marker and a reason still lists, or an unmarked one is not listed")


class KeepMarkerSwiftControlTest(FinderCase):
    def test_marker_text_in_a_string_still_lists(self):
        text = src(
            "import XCTest",
            "final class StringTests: XCTestCase {",
            "    func testStrings() {",
            '        let note = "// time-pinned-ok: a reason"; Thread.sleep(forTimeInterval: 0.3)',
            "        Thread.sleep(forTimeInterval: 0.9)",
            "    }",
            "}",
        )
        self.put("Tests/StringTests.swift", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(self.rows(out), pinned(
            "Tests/StringTests.swift", text,
            ("forTimeInterval: 0.3)", "sleep"), ("forTimeInterval: 0.9)", "sleep")),
            "a marker inside a string is read as a comment")


class KeepMarkerOutputTest(FinderCase):
    def test_summary_excludes_kept_lines_and_says_how_many(self):
        self.put("tests/test_mixed.py", MIXED_KEPT)
        proc = run(self.root)
        lines = proc.stdout.splitlines()
        self.assertIn("tests/test_mixed.py:%d: sleep: time.sleep(4)" % lineno(MIXED_KEPT, "time.sleep(4)"), lines,
                      "the unmarked sleep is missing from the text output")
        self.assertTrue(any(line.startswith("tests/test_mixed.py:%d: elapsed-assert:" % lineno(MIXED_KEPT, "t0 < 2"))
                            for line in lines),
                        "the marked elapsed-assert is missing from the text output")
        kept = [lineno(MIXED_KEPT, n) for n in ("time.sleep(1)", "p.wait(timeout=3)")]
        self.assertFalse([line for line in lines if any(line.startswith("tests/test_mixed.py:%d:" % k)
                                                        for k in kept)],
                         "a kept line is printed in the text output")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertTrue(lines[-1].startswith(
            "2 time-pinned in 1 files (sleep 1, elapsed-assert 1, test-cap 0, wait-cap 0)"),
            "the summary does not count the listed lines: " + lines[-1])
        self.assertIn("kept 2", lines[-1], "the summary does not say how many lines were kept")

    def test_json_omits_kept_findings_and_counts_only_listed(self):
        self.put("tests/test_mixed.py", MIXED_KEPT)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        rows = self.rows(out)
        self.assertIn(("tests/test_mixed.py", lineno(MIXED_KEPT, "t0 < 2"), "elapsed-assert"), rows,
                      "the marked elapsed-assert is missing from the JSON findings")
        self.assertEqual(rows, pinned(
            "tests/test_mixed.py", MIXED_KEPT, ("time.sleep(4)", "sleep"), ("t0 < 2", "elapsed-assert")),
            "a kept line is in the JSON findings")
        self.assertEqual(out["counts"], {"sleep": 1, "elapsed-assert": 1, "test-cap": 0, "wait-cap": 0},
                         "the JSON counts do not match the listed lines")

    def test_exit_0_when_only_kept_lines_remain(self):
        text = src(
            "import time",
            "",
            "def test_x(p):",
            "    time.sleep(1)  # time-pinned-ok: poll gap",
            "    p.wait(timeout=3)  # time-pinned-ok: child exits fast",
        )
        self.put("tests/test_only_kept.py", text)
        proc = run(self.root)
        lines = proc.stdout.splitlines()
        self.assertIn("kept 2", lines[-1], "the summary does not say how many lines were kept")
        self.assertEqual(proc.returncode, 0, "only kept lines remain, so the exit is not 0\n" + proc.stdout)

    def test_many_kept_lines_are_all_counted(self):
        lines = ["import time", "", "def test_many():"]
        lines += ["    time.sleep(%d)  # time-pinned-ok: poll gap %d" % (n, n) for n in range(1, 51)]
        lines += ["    time.sleep(999)"]
        text = src(*lines)
        self.put("tests/test_many.py", text)
        proc = run(self.root)
        out_lines = proc.stdout.splitlines()
        self.assertIn("tests/test_many.py:%d: sleep: time.sleep(999)" % lineno(text, "time.sleep(999)"), out_lines,
                      "the unmarked sleep is missing from the text output")
        self.assertTrue(out_lines[-1].startswith("1 time-pinned in 1 files (sleep 1,"),
                        "the summary counts the kept lines: " + out_lines[-1])
        self.assertIn("kept 50", out_lines[-1], "the summary does not count all 50 kept lines")


# ---- check mode: --check fails on a sleep, an elapsed-assert or an unread file only ---------------------

class CheckModeTest(FinderCase):
    """--check fails on a sleep, an elapsed-assert or an unread file. It does not fail on a wait-cap or a
    test-cap. The flag is new, so an unknown flag prints nothing. Each check run asserts the listing first,
    which names that cause and keeps every red a failure, never a crash."""

    def checked(self):
        proc = run(self.root, "--check", "--json")
        self.assertTrue(proc.stdout.strip(),
                        "--check printed no listing (exit %d, stderr %r): the flag is not recognised"
                        % (proc.returncode, proc.stderr[-200:]))
        return proc.returncode, json.loads(proc.stdout)

    def put_cap_only(self):
        text = src(
            "import pytest",
            "import subprocess",
            "",
            "@pytest.mark.timeout(30)",
            "def test_waits(p, cmd):",
            "    subprocess.run(cmd, timeout=5)",
            "    p.wait(timeout=3)",
        )
        self.put("tests/test_caps_only.py", text)
        return text

    def test_check_fails_on_a_sleep(self):
        text = src("import time", "", "def test_wait():", "    time.sleep(1)")
        self.put("tests/test_wait.py", text)
        _, plain = self.report()
        sleep_row = ("tests/test_wait.py", lineno(text, "time.sleep(1)"), "sleep")
        self.assertIn(sleep_row, self.rows(plain), "scope: the sleep is not listed without --check")
        code, out = self.checked()
        self.assertEqual(code, 1, "--check exits %d on a sleep, not 1" % code)
        self.assertIn(sleep_row, self.rows(out), "--check does not list the sleep")

    def test_check_fails_on_an_elapsed_assert(self):
        text = src(
            "import time",
            "",
            "def test_budget():",
            "    t0 = time.monotonic()",
            "    assert time.monotonic() - t0 < 1",
        )
        self.put("tests/test_budget.py", text)
        _, plain = self.report()
        row = ("tests/test_budget.py", lineno(text, "assert time.monotonic() - t0 < 1"), "elapsed-assert")
        self.assertIn(row, self.rows(plain), "scope: the elapsed-assert is not listed without --check")
        code, out = self.checked()
        self.assertEqual(code, 1, "--check exits %d on an elapsed-assert, not 1" % code)
        self.assertIn(row, self.rows(out), "--check does not list the elapsed-assert")

    def test_check_fails_on_an_unread_file(self):
        self.put("tests/test_bad.py", "def broken(:\n    pass\n")
        plain = json.loads(run(self.root, "--json").stdout)
        self.assertEqual([u["path"] for u in plain["unread"]], ["tests/test_bad.py"],
                         "scope: the file is not listed unread without --check")
        code, out = self.checked()
        self.assertEqual(code, 2, "--check exits %d on an unread file alone, not 2" % code)
        self.assertEqual([u["path"] for u in out["unread"]], ["tests/test_bad.py"],
                         "--check does not list the unread file")

    def test_check_passes_when_only_wait_caps_and_test_caps_are_listed(self):
        self.put_cap_only()
        _, plain = self.report()
        self.assertEqual({cat for _, _, cat in self.rows(plain)}, {"wait-cap", "test-cap"},
                         "scope: the caps are not listed without --check")
        code, _ = self.checked()
        self.assertEqual(code, 0, "--check fails on a wait-cap or a test-cap (exit %d)" % code)

    def test_without_the_check_a_cap_only_fixture_still_exits_1(self):
        text = self.put_cap_only()
        code, out = self.report()
        self.assertEqual(code, 1, "without --check a wait-cap or a test-cap exits %d, not 1" % code)
        self.assertEqual(self.rows(out), pinned(
            "tests/test_caps_only.py", text,
            ("@pytest.mark.timeout(30)", "test-cap"), ("subprocess.run(cmd, timeout=5)", "wait-cap"),
            ("p.wait(timeout=3)", "wait-cap"),
        ))


# ---- an assertLess on a result's .elapsed is an elapsed-assert (lint/test_wait_pid.py has four) --------

class AssertLessElapsedTest(FinderCase):
    def test_assertless_on_an_elapsed_attribute_is_an_elapsed_assert(self):
        text = src(
            "import unittest",
            "",
            "class WaitTest(unittest.TestCase):",
            "    def test_returns_at_once(self):",
            "        r = run_child()",
            "        self.assertLess(r.elapsed, 5)",
            "",
            "    def test_message_after_the_bound(self):",
            "        r = run_child()",
            "        self.assertLess(r.elapsed, 5, \"did not return at once\")",
            "",
            "    def test_other_name_and_bound(self):",
            "        result = run_child()",
            "        self.assertLess(result.elapsed, 10)",
        )
        self.put("tests/test_wait_elapsed.py", text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "scope: the fixture was not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_wait_elapsed.py", text,
            ("self.assertLess(r.elapsed, 5)", "elapsed-assert"),
            ("did not return at once", "elapsed-assert"),
            ("self.assertLess(result.elapsed, 10)", "elapsed-assert"),
        ), "an assertLess on a result's .elapsed is not listed as elapsed-assert")

    def test_assertless_on_a_count_or_an_elapsed_message_is_clean(self):
        text = src(
            "import time",
            "import unittest",
            "",
            "class CleanTest(unittest.TestCase):",
            "    def test_count(self):",
            "        r = run_child()",
            "        self.assertLess(r.count, 5)",
            "",
            "    def test_elapsed_only_in_the_message(self):",
            "        r = run_child()",
            "        self.assertLess(len(r.out), 5, \"elapsed %s\" % r.elapsed)",
            "",
            "    def test_scope_sleep(self):",
            "        time.sleep(1)",
        )
        self.put("tests/test_wait_clean.py", text)
        code, out = self.report()
        sleep_row = ("tests/test_wait_clean.py", lineno(text, "time.sleep(1)"), "sleep")
        self.assertIn(sleep_row, self.rows(out), "scope: the fixture's sleep is not listed, so it was not scanned")
        self.assertEqual({row for row in self.rows(out) if row[2] == "elapsed-assert"}, set(),
                         "an assertLess on r.count or on a message is listed as elapsed-assert")

    def test_value_checks_on_elapsed_are_not_elapsed_asserts(self):
        # An equality checks one value. It sets no bound on the clock, so it is not a wall-clock bound.
        text = src(
            "import time",
            "import unittest",
            "",
            "class ValueTest(unittest.TestCase):",
            "    def test_zero_elapsed(self):",
            "        job = run_child()",
            "        assert job.elapsed == 0",
            "",
            "    def test_exact_elapsed(self):",
            "        stats = run_child()",
            "        self.assertEqual(stats.elapsed, 3)",
            "",
            "    def test_scope_sleep(self):",
            "        time.sleep(1)",
        )
        self.put("tests/test_value_elapsed.py", text)
        code, out = self.report()
        sleep_row = ("tests/test_value_elapsed.py", lineno(text, "time.sleep(1)"), "sleep")
        self.assertIn(sleep_row, self.rows(out), "scope: the fixture's sleep is not listed, so it was not scanned")
        self.assertEqual({row for row in self.rows(out) if row[2] == "elapsed-assert"}, set(),
                         "an equality on .elapsed is listed as elapsed-assert, but it is a value check, not a bound")

    def helper_bound_rows(self, assert_line):
        """Scans one fixture whose test holds assert_line, with a sleep as the scope sentinel. Returns (text, rows)."""
        rel = "tests/test_helper_bound.py"
        text = src(
            "import time",
            "import unittest",
            "",
            "class HelperBoundTest(unittest.TestCase):",
            "    def test_bound(self):",
            "        r = run_child()",
            "        " + assert_line,
            "",
            "    def test_scope_sleep(self):",
            "        time.sleep(1)",
        )
        self.put(rel, text)
        _, out = self.report()
        sleep_row = (rel, lineno(text, "time.sleep(1)"), "sleep")
        self.assertIn(sleep_row, self.rows(out), "scope: the fixture's sleep is not listed, so it was not scanned")
        return text, self.rows(out)

    def test_bound_on_elapsed_inside_a_helper_call_is_an_elapsed_assert(self):
        line = "assert to_ms(r.elapsed) < 100"
        text, rows = self.helper_bound_rows(line)
        self.assertIn(("tests/test_helper_bound.py", lineno(text, line), "elapsed-assert"), rows,
                      "an assert bound on to_ms(r.elapsed) is not listed as elapsed-assert")

    def test_assertless_bound_on_elapsed_inside_a_helper_call_is_an_elapsed_assert(self):
        line = "self.assertLess(to_ms(r.elapsed), 100)"
        text, rows = self.helper_bound_rows(line)
        self.assertIn(("tests/test_helper_bound.py", lineno(text, line), "elapsed-assert"), rows,
                      "an assertLess bound on to_ms(r.elapsed) is not listed as elapsed-assert")


# ---- a file over 1 MB is read, a file over 8 MB is unread ------------------------------------------

EIGHT_MB = 8 * 1024 * 1024  # 8 MiB: over the 8,000,000 bytes that "8 MB" may also mean


def comment_padded(total, head, tail):
    """Python source of at least `total` bytes: the head lines, comment lines of 100 bytes each, then the tail
    lines. Comments scan in a fraction of a second, so the byte count is the only thing a case probes."""
    fixed = len(src(*head, *tail).encode("utf-8"))
    pad = ["# " + "p" * 97] * max(0, -(-(total - fixed) // 100))  # 100 bytes a line, newline included
    return src(*head, *pad, *tail)


class BigFileTest(FinderCase):
    def test_a_file_over_one_megabyte_is_read_and_its_late_sleep_is_listed(self):
        # About 1.75 MB. merge/test_merge.py is the real file over the 1 MB limit, at 1.7 MB. The sleep sits
        # past the first megabyte, so a read that stops there misses it.
        text = comment_padded(1_750_000, ["import time"], ["", "def test_late():", "    time.sleep(1)"])
        size = len(text.encode("utf-8"))
        self.assertTrue(1_000_000 < size < 2_000_000, "scope: the fixture is %d bytes, not 1 MB to 2 MB" % size)
        self.put("tests/test_big.py", text)
        proc = run(self.root, "--json")
        out = json.loads(proc.stdout)
        self.assertEqual(out["unread"], [], "a file over 1 MB is listed unread, not read")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_big.py", text, ("time.sleep(1)", "sleep"),
        ), "the sleep past the 1 MB mark is not listed")
        self.assertEqual(proc.returncode, 1, proc.stdout[-200:])

    def over_cap_text(self):
        # Over 8 MB under both readings. The sleep sits near the top, so a read that scans the file lists it.
        text = comment_padded(EIGHT_MB + 1, ["import time", "", "def test_head():", "    time.sleep(1)"],
                              ["", "def test_tail():", "    pass"])
        self.assertGreater(len(text.encode("utf-8")), EIGHT_MB, "scope: the fixture is not over 8 MiB")
        return text

    def test_a_file_over_8_mb_is_listed_unread(self):
        self.put("tests/test_over_cap.py", self.over_cap_text())
        proc = run(self.root, "--json")
        out = json.loads(proc.stdout)
        self.assertEqual([u["path"] for u in out["unread"]], ["tests/test_over_cap.py"],
                         "a file over 8 MB is read, not listed unread")
        self.assertEqual(proc.returncode, 2, "a file over 8 MB alone exits %d, not 2" % proc.returncode)

    def test_a_file_over_8_mb_is_not_scanned(self):
        self.put("tests/test_over_cap.py", self.over_cap_text())
        out = json.loads(run(self.root, "--json").stdout)
        self.assertEqual(self.rows(out), set(), "a file over 8 MB is scanned: its sleep is listed as a finding")

    def test_a_file_under_8_mb_and_an_empty_file_are_read(self):
        text = comment_padded(7 * 1024 * 1024, ["import time", "", "def test_head():", "    time.sleep(1)"], [""])
        self.assertLess(len(text.encode("utf-8")), 8_000_000, "scope: the fixture is not under 8 MB")
        self.put("tests/test_under_cap.py", text)
        self.put("tests/test_empty.py", "")
        proc = run(self.root, "--json")
        out = json.loads(proc.stdout)
        self.assertEqual(out["unread"], [], "a file under 8 MB or an empty file is listed unread")
        self.assertEqual(self.rows(out), pinned(
            "tests/test_under_cap.py", text, ("time.sleep(1)", "sleep"),
        ), "the sleep in a file under 8 MB is not listed")
        self.assertEqual(proc.returncode, 1, proc.stdout[-200:])


# ---- a clock read that a same-file helper returns, followed into the test that calls the helper -------

class HelperFollowTest(FinderCase):
    """A test's call to a helper in the same file. A clock read that the helper returns reaches the assert
    that holds the call, one helper deep or two. A helper that no test calls, and a local that shadows a
    helper's name, are not followed. The two red cases fail on the old code. The three controls pass on it."""

    def test_helper_that_sleeps_is_listed_at_its_sleep_once(self):
        text = src(
            "import time",
            "",
            "",
            "def _settle():",
            "    time.sleep(1)",
            "",
            "",
            "def test_waits():",
            "    _settle()",
            "    assert True",
        )
        self.put("tests/test_sleep_helper.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_sleep_helper.py", text, ("time.sleep(1)", "sleep"),
        ), "a sleep in a helper that a test calls is not listed once, at its own line")
        self.assertEqual(code, 1)

    def test_clock_read_a_helper_returns_reaches_the_test_assert(self):
        text = src(
            "import time",
            "",
            "",
            "def _age(t0):",
            "    return time.monotonic() - t0",
            "",
            "",
            "def test_budget():",
            "    t0 = time.monotonic()",
            "    assert _age(t0) < 1",
        )
        self.put("tests/test_one_helper.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_one_helper.py", text, ("assert _age(t0) < 1", "elapsed-assert"),
        ), "a clock read that a same-file helper returns is not followed into the test's assert")
        self.assertEqual(code, 1)

    def test_clock_read_two_helpers_deep_reaches_the_test_assert(self):
        text = src(
            "import time",
            "",
            "",
            "def _now():",
            "    return time.monotonic()",
            "",
            "",
            "def _age(t0):",
            "    return _now() - t0",
            "",
            "",
            "def test_budget():",
            "    t0 = time.monotonic()",
            "    assert _age(t0) < 1",
        )
        self.put("tests/test_two_deep.py", text)
        code, out = self.report()
        self.assertEqual(self.rows(out), pinned(
            "tests/test_two_deep.py", text, ("assert _age(t0) < 1", "elapsed-assert"),
        ), "a clock read two same-file helpers deep is not followed into the test's assert")
        self.assertEqual(code, 1)

    def test_helper_no_test_calls_is_not_followed(self):
        text = src(
            "import time",
            "",
            "",
            "def _age(t0):",
            "    return time.monotonic() - t0",
            "",
            "",
            "def test_fast():",
            "    assert time.time() < 0",
        )
        self.put("tests/test_uncalled.py", text)
        code, out = self.report()
        sibling = ("tests/test_uncalled.py", lineno(text, "assert time.time() < 0"), "elapsed-assert")
        self.assertIn(sibling, self.rows(out), "scope: the sibling assert is not listed, so the file was not read")
        self.assertEqual(self.rows(out), {sibling},
                         "a helper that no test calls is followed: its clock return is listed")
        self.assertEqual(code, 1)

    def test_local_that_shadows_a_helper_name_is_not_followed(self):
        text = src(
            "import time",
            "",
            "",
            "def _age(t0):",
            "    return time.monotonic() - t0",
            "",
            "",
            "def test_shadowed():",
            "    def _age(t0):",
            "        return 0.0",
            "    t0 = time.monotonic()",
            "    assert _age(t0) < 1",
            "    assert time.time() < 0",
        )
        self.put("tests/test_shadowed.py", text)
        code, out = self.report()
        sibling = ("tests/test_shadowed.py", lineno(text, "assert time.time() < 0"), "elapsed-assert")
        self.assertIn(sibling, self.rows(out), "scope: the sibling assert is not listed, so the file was not read")
        self.assertEqual(self.rows(out), {sibling},
                         "a call to a local that shadows a helper's name is followed to the module helper")
        self.assertEqual(code, 1)


# ---- check mode with --base: only a sleep or an elapsed-assert on a line the branch adds fails ------------

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
# ---- check tools, shell and a `sleep` child process ----------------------------------------------

PY_HEAD = "#!/usr/bin/env python3\n"
SH_HEAD = "#!/usr/bin/env bash\n"
CHECK_WORDS = ("check checks test tests smoke shoot shot shots screen screens screenshot verify lint audit e2e sim "
               "selftest probe").split()


class TableCase(FinderCase):
    """A table maps a row name to (source, wanted categories). Each row is its own file, so one run of the
    finder answers the whole table and a wrong row is named in the diff."""

    maxDiff = None

    def assert_table(self, path, table):
        for name, (text, _) in table.items():
            self.put(path % name, text)
        _, out = self.report()
        got = {name: sorted(f["category"] for f in out["findings"] if f["path"] == path % name) for name in table}
        self.assertEqual(got, {name: wanted for name, (_, wanted) in table.items()})


class SleepChildTest(TableCase):
    def test_a_python_sleep_child_is_a_sleep_and_a_stand_in_process_is_not(self):
        def py(*lines):
            return src("import os", "import subprocess", "from subprocess import Popen", *lines)

        self.assert_table("tests/test_%s.py", {
            "run": (py('subprocess.run(["sleep", "6"])'), ["sleep"]),
            "check_call_tuple": (py('subprocess.check_call(("sleep", "6"))'), ["sleep"]),
            "own_wrapper": (py('command(["sleep", WAIT])'), ["sleep"]),
            "os_system": (py('os.system("sleep 6")'), ["sleep"]),
            "shell_true": (py('subprocess.run("sleep 6", shell=True)'), ["sleep"]),
            "os_system_f_string": (py('os.system(f"sleep {WAIT}")'), ["sleep"]),
            "shell_true_f_string": (py('run(f"sleep {n}", shell=True)'), ["sleep"]),
            "capped_poll": (py("for i in range(50):", "    if ready():", "        break",
                               '    subprocess.run(["sleep", "1"])'), ["wait-cap"]),
            "popen": (py('subprocess.Popen(["sleep", "300"])'), []),
            "bare_popen": (py('Popen(["sleep", "300"])'), []),
            "second_argument": (py('record(log, ["sleep", "6"])'), []),
            "sleep_as_a_later_word": (py('subprocess.run(["echo", "sleep"])'), []),
            "echoed": (py('os.system("echo sleep 6")'), []),
            "echoed_f_string": (py('os.system(f"echo sleep {WAIT}")'), []),
            "asserted_argv": (py('self.assertEqual(["sleep", "6"], argv)'), []),
            "mock_called_with": (py('fake.assert_called_with(["sleep", "6"])'), []),
            "printed": (py('print("sleep 6")  # subprocess.run(["sleep", "6"])'), []),
        })

    def test_a_js_sleep_child_is_a_sleep_and_a_stand_in_process_is_not(self):
        self.assert_table("tests/%s.mjs", {
            "exec_sync": (src('execSync("sleep 5");'), ["sleep"]),
            "spawn_sync": (src('spawnSync("sleep", ["5"]);'), ["sleep"]),
            "exec_file_sync": (src('execFileSync("sleep", ["5"]);'), ["sleep"]),
            "after_slashes_in_a_string": (src('const u = "http://x"; execSync("sleep 5");'), ["sleep"]),
            "spawn": (src('spawn("sleep", ["300"]);'), []),
            "echoed": (src('execSync("echo sleep 5");'), []),
            "in_a_comment": (src('// execSync("sleep 5");'), []),
            "in_a_string": (src("""const s = 'execSync("sleep 5")';"""), []),
            "in_a_template": (src("const s = `", 'execSync("sleep 5");', "`;"), []),
        })

    def test_each_sleep_child_of_a_python_screen_check_is_listed(self):
        text = PY_HEAD + src(
            "WAIT = '6'",
            "def fold(tool, udid):",
            '    command([tool("duo-fold"), udid])',
            '    command(["sleep", WAIT])  # after the fold',
            "def link(self):",
            '    command(["sleep", WAIT])  # after the link',
            "def home(self):",
            '    command(["sleep", WAIT])  # after the close',
        )
        self.put("bin/screen-check", text)
        code, out = self.report()
        self.assertEqual((code, self.rows(out)), (1, pinned(
            "bin/screen-check", text,
            ("# after the fold", "sleep"), ("# after the link", "sleep"), ("# after the close", "sleep"))))


class CheckToolSelectionTest(TableCase):
    def test_a_script_named_for_a_check_is_read_and_no_other(self):
        py, js = 'import time\ntime.sleep(1)\n', JS_SLEEP + "\n"
        hit = {f"tools/{word}-app.sh": "sleep 1\n" for word in CHECK_WORDS}
        hit.update({
            "tools/app_smoke.py": py, "tools/app.verify.ts": js, "tools/check.bash": "sleep 1\n",
            "tools/check.zsh": "sleep 1\n", "tools/check.mjs": js, "tools/check.cjs": js, "tools/check.js": js,
            "tools/check.mts": js, "tools/check.cts": js,
            "bin/screen-check": PY_HEAD + py, "bin/sim-probe": SH_HEAD + "sleep 1\n",
            "bin/db-selftest": "#!/bin/sh\nsleep 1\n", "bin/ui-shot": "#!/bin/zsh\nsleep 1\n",
            "bin/web-audit": "#!/usr/bin/env node\n" + js,
            "skills/own/scripts/modern-screenshot.umd.js": js,
        })
        miss = {
            "tools/deploy.sh": "sleep 1\n", "tools/checker.sh": "sleep 1\n", "tools/latest.py": py,
            "bin/deploy": SH_HEAD + "sleep 1\n", "bin/bare-check": "sleep 1\n",
            "bin/ruby-check": "#!/usr/bin/env ruby\nsleep 1\n", "docs/mockups/screen-check.py": py,
            "vendor/check.js": js, "web/check.min.js": js, "tools/check.md": "sleep 1\n",
            "skills/impeccable/scripts/modern-screenshot.umd.js": js,  # vendored: check_retired_names.SKIP
        }
        for rel, text in {**hit, **miss}.items():
            self.put(rel, text)
        _, out = self.report()
        self.assertEqual(sorted({f["path"] for f in out["findings"]}), sorted(hit))

    def test_a_check_tool_over_8_mb_is_unread_never_clean(self):
        self.put("tools/big-check.sh", "#\n" * (4 * 1024 * 1024 + 1) + "sleep 1\n")
        proc = run(self.root)
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("UNREAD tools/big-check.sh:", proc.stdout)


class ShellSleepTest(TableCase):
    def test_a_sleep_in_command_position_is_listed_and_the_word_elsewhere_is_not(self):
        hit = {
            "plain": "sleep 5\n",
            "case_arm": 'case $1 in\n  flat) hinge_do open; sleep 5 ;;\nesac\n',
            "after_and": "ready && sleep 1\n",
            "after_or": "ready || sleep 1\n",
            "after_then": "if ready; then sleep 1; fi\n",
            "subshell": "( sleep 1 )\n",
            "braces": "{ sleep 1; }\n",
            "after_a_comment_opener_in_a_string": 'echo "# step"; sleep 4\n',
            "after_a_heredoc_with_a_lone_quote": "cat <<EOF\ndon't\nEOF\nsleep 3\n",
            "while_true_with_no_exit": "while true; do poke; sleep 5; done\n",
            "group_waited_on": '{ sleep 30; kill "$pid"; }\n',
            "group_before_a_background": "{ sleep 2; }; poke &\n",
        }
        miss = {
            "comment": "# sleep 5\n",
            "double_quoted": 'echo "sleep 5"\n',
            "single_quoted": "echo 'wait; sleep 5'\n",
            "multi_line_string": 'echo "\nsleep 5\n"\n',
            "heredoc_body": "cat <<'EOF'\ndon't\nsleep 9\nEOF\n",
            "argument": "echo sleep 5\n",
            "function_argument": "fake sleep 5\n",
            "command_v": "command -v sleep\n",
            "background": "sleep 30 &\n",
            "background_subshell": '( sleep 30; kill "$pid" ) &\n',
            "background_braces": '{ sleep 30; kill "$pid"; } &\n',
            "longer_word": "sleepy 5\n",
        }
        table = {name: (SH_HEAD + text, ["sleep"]) for name, text in hit.items()}
        table.update({name: (SH_HEAD + text, []) for name, text in miss.items()})
        self.assert_table("tests/%s.sh", table)

    def test_a_shell_poll_needs_a_condition_and_a_cap_to_be_a_hang_guard(self):
        poll = {
            "for_list": 'for i in 1 2 3 4 5; do\n  kill -0 "$c" 2>/dev/null || break\n  sleep 1\ndone\n',
            "for_brace_range": "for i in {1..10}; do\n  ready && break\n  sleep 1\ndone\n",
            "while_test_and_counter": 'while [ ! -f up ] && [ "$n" -lt 50 ]; do\n  n=$((n+1))\n  sleep 1\ndone\n',
            "until_and_counter": 'until ready; do\n  i=$((i+1))\n  [ "$i" -gt 30 ] && exit 1\n  sleep 1\ndone\n',
            "clock_cap_and_a_variable": (
                'start=$SECONDS\nwhile :; do\n  try_dir "$D" && return 0\n'
                '  if [ $((SECONDS - start)) -ge "$wait_s" ]; then\n    echo held >&2\n    exit 1\n  fi\n'
                '  sleep "$POLL"\ndone\n'),
            "break_after_a_probe": 'for i in 1 2 3; do\n  curl -fs "$url" && break\n  sleep 1\ndone\n',
            "exit_0_after_a_test": 'for i in 1 2 3; do\n  [ -f "$f" ] && exit 0\n  sleep 1\ndone\n',
            "return_0_in_an_if": 'for i in 1 2 3; do\n  if ready; then return 0; fi\n  sleep 1\ndone\n',
        }
        fixed = {
            "no_cap": "until [ -f up ]; do\n  sleep 1\ndone\n",
            "no_condition": "for i in 1 2 3; do\n  poke\n  sleep 2\ndone\n",
            "counter_only": 'while [ "$n" -lt 5 ]; do\n  n=$((n+1))\n  sleep 1\ndone\n',
            "for_over_files": "for f in *.txt; do\n  ready && break\n  sleep 1\ndone\n",
            "after_the_loop": "for i in 1 2 3; do\n  ready && break\ndone\nsleep 1\n",
            "exit_only_on_an_error": 'for s in a b; do\n  launch "$s" || exit $?\n  sleep 6\ndone\n',
        }
        table = {name: (SH_HEAD + text, ["wait-cap"]) for name, text in poll.items()}
        table.update({name: (SH_HEAD + text, ["sleep"]) for name, text in fixed.items()})
        self.assert_table("tests/%s.sh", table)

    def test_every_shell_test_name_is_read(self):
        paths = ["test_a.sh", "b_test.sh", "c-selftest.sh", "tests/d.sh", "test/e.bash"]
        for rel in paths:
            self.put(rel, "sleep 1\n")
        _, out = self.report()
        self.assertEqual(sorted(f["path"] for f in out["findings"]), sorted(paths))

    def test_a_shell_marker_with_a_reason_keeps_only_its_own_sleep(self):
        text = SH_HEAD + src(
            "sleep 1  # time-pinned-ok: the device needs it",
            "sleep 2  # time-pinned-ok:",
            'echo "# time-pinned-ok: text"; sleep 3',
        )
        self.put("tests/run.sh", text)
        _, out = self.report()
        self.assertEqual(self.rows(out), pinned("tests/run.sh", text, ("sleep 2", "sleep"), ("sleep 3", "sleep")))
        self.assertIn("; kept 1", run(self.root).stdout.splitlines()[-1])


OLD_SLEEP_FILE = src("import time", "", "def test_wait():", "    time.sleep(1)")
BUDGET_BASE = src("import time", "", "def test_budget():", "    t0 = time.monotonic()", "    total = 1 + 1",
                  "    assert total == 2")
FINDING_ROW = re.compile(r"^(?P<path>[^\s:]+):(?P<line>[0-9]+): (?P<cat>[a-z-]+): ")
OLD_COUNT = re.compile(r"\b([0-9]+) old\b")
BASE_PRODUCT = src("import os", "import subprocess", "", "", "def wait():", "    return os.getpid()")
FIXED_ANCHOR = "hooks/anchor_user.py"  # a product line the finder flags today: each fixed-number case lists it as its scope
FIXED_ANCHOR_TEXT = "ANCHOR_TIMEOUT = 30\n"


class BaseModeCase(FinderCase):
    """Each case is a throwaway git repo. The commit `base` is the merge base, and the change under test is
    committed on top of it. The new mode runs as `--check --base base`. Each case first runs today's `--check`
    on the same tree (scope, test-practices P7), so the finding a case relies on is shown to exist before the
    new mode judges it. The new mode's first assert is that it printed a listing at all: a flag the finder does
    not take exits 2 with no stdout, and that cause names itself, rather than passing by accident."""

    def setUp(self):
        super().setUp()
        self.git("init", "-q")

    def git(self, *args):
        proc = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True, env=GIT_ENV)
        self.assertEqual(proc.returncode, 0, "fixture git %s failed: %s" % (args[0], proc.stderr))
        return proc.stdout

    def commit(self, msg, files):
        for rel, text in files.items():
            self.put(rel, text)
        self.git("add", "-A")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", msg)

    def base(self, files):
        self.commit("base", files)
        self.git("branch", "base")

    def change(self, files):
        self.commit("change", files)

    def plain(self):
        proc = run(self.root, "--check")
        return proc.returncode, proc.stdout

    def new_run(self, ref="base"):
        """The --check --base run, with its stderr. PYTHONWARNINGS is stripped from the child, so an environment
        filter cannot hide a warning that the finder prints."""
        env = {k: v for k, v in os.environ.items() if k != "PYTHONWARNINGS"}
        return run(self.root, "--check", "--base", ref, env=env)

    def new_mode(self, ref="base"):
        proc = self.new_run(ref)
        self.assertTrue(proc.stdout.strip(),
                        "--check --base %s printed no listing (exit %d, stderr %r): the flag is not recognised"
                        % (ref, proc.returncode, proc.stderr[-200:]))
        return proc.returncode, proc.stdout

    def rows(self, stdout):
        found = set()
        for line in stdout.splitlines():
            m = FINDING_ROW.match(line)
            if m:
                found.add((m.group("path"), int(m.group("line")), m.group("cat")))
        return found

    def old_count(self, stdout):
        found = OLD_COUNT.findall(stdout)
        self.assertEqual(len(found), 1, "the output does not print one count of old findings: %r" % stdout[-300:])
        return int(found[0])

    def assert_remedy(self, stdout, path, line):
        lines = stdout.splitlines()
        at = [n for n, text in enumerate(lines) if text.startswith("%s:%d: " % (path, line))]
        self.assertTrue(at, "no row names %s:%d" % (path, line))
        self.assertTrue(any("remedy" in text for text in lines[at[0]:at[0] + 2]),
                        "the new finding at %s:%d has no one-line remedy" % (path, line))

    def test_old_sleep_in_an_untouched_file_passes_and_is_not_counted(self):
        self.base({"tests/test_old.py": OLD_SLEEP_FILE})
        self.change({"tests/test_plain.py": "def test_plain():\n    assert 1 == 1\n"})
        _, plain_out = self.plain()
        self.assertEqual(self.rows(plain_out), pinned("tests/test_old.py", OLD_SLEEP_FILE, ("time.sleep(1)", "sleep")),
                         "scope: today's --check does not list the old sleep")
        code, out = self.new_mode()
        self.assertEqual(code, 0, "--check --base exits %d on an old sleep the branch did not touch, not 0" % code)
        self.assertEqual(self.rows(out), set(), "--check --base lists an old sleep the branch did not touch")
        self.assertEqual(self.old_count(out), 0, "--check --base counts an old sleep in a file the branch did not touch: the file is read")

    def test_unreadable_file_the_branch_did_not_touch_is_not_read_or_listed(self):
        self.base({"tests/test_bad.py": "def broken(:\n    pass\n"})
        self.change({"tests/test_plain.py": "def test_plain():\n    assert 1 == 1\n"})
        _, plain_out = self.plain()
        self.assertIn("UNREAD tests/test_bad.py: ", plain_out, "scope: today's --check does not read the unreadable file")
        code, out = self.new_mode()
        self.assertEqual(code, 0, "--check --base exits %d on an unreadable file the branch did not touch, not 0" % code)
        self.assertNotIn("UNREAD", out, "--check --base reads or lists an unreadable file the branch did not touch")
        self.assertIn("0 unread", out, "--check --base does not report 0 unread when the only unreadable file is untouched")

    def test_new_sleep_added_to_a_file_with_an_old_one_fails_and_names_file_and_line(self):
        self.base({"tests/test_old.py": OLD_SLEEP_FILE})
        text = OLD_SLEEP_FILE + src("", "def test_new():", "    time.sleep(2)")
        self.change({"tests/test_old.py": text})
        new = ("tests/test_old.py", lineno(text, "time.sleep(2)"), "sleep")
        _, plain_out = self.plain()
        self.assertIn(new, self.rows(plain_out), "scope: today's --check does not list the new sleep")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on a new sleep, not 1" % code)
        self.assertEqual(self.rows(out), {new}, "--check --base does not list exactly the new sleep at its file and line")
        self.assert_remedy(out, new[0], new[1])
        self.assertEqual(self.old_count(out), 1, "--check --base does not count the old sleep it let stand")

    def test_new_elapsed_assert_fails_and_names_file_and_line(self):
        self.base({"tests/test_budget.py": BUDGET_BASE})
        text = BUDGET_BASE + "    assert time.monotonic() - t0 < 1\n"
        self.change({"tests/test_budget.py": text})
        new = ("tests/test_budget.py", lineno(text, "assert time.monotonic() - t0 < 1"), "elapsed-assert")
        _, plain_out = self.plain()
        self.assertIn(new, self.rows(plain_out), "scope: today's --check does not list the new elapsed-assert")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on a new elapsed-assert, not 1" % code)
        self.assertEqual(self.rows(out), {new}, "--check --base does not list exactly the new elapsed-assert")
        self.assert_remedy(out, new[0], new[1])
        self.assertEqual(self.old_count(out), 0, "--check --base counts an old finding in a file the base had clean")

    def test_old_sleep_pushed_down_by_lines_added_above_it_passes(self):
        self.base({"tests/test_old.py": OLD_SLEEP_FILE})
        text = src("import time", "import os", "import sys", "", "def test_wait():", "    time.sleep(1)")
        self.change({"tests/test_old.py": text})
        moved = ("tests/test_old.py", lineno(text, "time.sleep(1)"), "sleep")
        self.assertNotEqual(moved[1], lineno(OLD_SLEEP_FILE, "time.sleep(1)"), "scope: the sleep did not move")
        _, plain_out = self.plain()
        self.assertIn(moved, self.rows(plain_out), "scope: today's --check does not list the moved sleep")
        code, out = self.new_mode()
        self.assertEqual(code, 0, "--check --base fails on a sleep that only moved (exit %d), not 0" % code)
        self.assertEqual(self.rows(out), set(), "--check --base lists a sleep that only moved down the file")
        self.assertEqual(self.old_count(out), 1, "--check --base does not count the moved sleep as an old finding")

    def test_new_sleep_with_the_keep_marker_and_a_reason_passes(self):
        self.base({"tests/test_wait.py": src("import time", "", "def test_wait():", "    pass")})
        text = src("import time", "", "def test_wait():",
                   "    time.sleep(1)  # time-pinned-ok: waits for the fake server to bind")
        self.change({"tests/test_wait.py": text})
        _, plain_out = self.plain()
        self.assertIn("kept 1", plain_out, "scope: today's --check does not keep the marked sleep")
        code, out = self.new_mode()
        self.assertEqual(code, 0, "--check --base fails on a new sleep the keep marker holds (exit %d), not 0" % code)
        self.assertEqual(self.rows(out), set(), "--check --base lists a new sleep that carries the keep marker")

    def test_new_elapsed_assert_with_the_keep_marker_still_fails(self):
        self.base({"tests/test_budget.py": BUDGET_BASE})
        text = BUDGET_BASE + "    assert time.monotonic() - t0 < 1  # time-pinned-ok: budget checked by hand\n"
        self.change({"tests/test_budget.py": text})
        new = ("tests/test_budget.py", lineno(text, "assert time.monotonic() - t0 < 1"), "elapsed-assert")
        _, plain_out = self.plain()
        self.assertIn(new, self.rows(plain_out), "scope: today's --check does not list the marked elapsed-assert")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on a new elapsed-assert with the keep marker, not 1" % code)
        self.assertEqual(self.rows(out), {new}, "the keep marker lets a new elapsed-assert through in --check --base")
        self.assert_remedy(out, new[0], new[1])

    def test_base_ref_that_does_not_exist_exits_2_with_an_unknown_line(self):
        self.base({"tests/test_old.py": OLD_SLEEP_FILE})
        self.change({"tests/test_plain.py": "def test_plain():\n    assert 1 == 1\n"})
        code, out = self.new_mode("no-such-ref")
        self.assertEqual(code, 2, "--check --base with a ref that does not exist exits %d, not 2" % code)
        unknown = [line for line in out.splitlines() if line.startswith("unknown")]
        self.assertTrue(unknown, "--check --base with a ref that does not exist prints no unknown line: %r" % out[-200:])
        self.assertIn("no-such-ref", unknown[0], "the unknown line does not name the ref")

    def test_plain_check_without_a_base_still_fails_on_an_old_sleep(self):
        self.base({"tests/test_old.py": OLD_SLEEP_FILE})
        code, out = self.plain()
        self.assertEqual(code, 1, "plain --check exits %d on an old sleep, not 1 as today" % code)
        self.assertEqual(self.rows(out), pinned("tests/test_old.py", OLD_SLEEP_FILE, ("time.sleep(1)", "sleep")),
                         "plain --check does not list the old sleep as today")

    def test_a_sleep_in_a_string_or_a_comment_on_an_added_line_is_not_a_finding(self):
        self.base({"tests/test_doc.py": src("import time", "", "def test_doc():", "    pass")})
        doc = src(
            "import time",
            "",
            "def test_doc():",
            '    """Do not call time.sleep(4) here: the docstring is text."""',
            '    label = "time.sleep(5) inside a string"',
            '    note = """',
            "    time.sleep(6) inside a multi-line string",
            '    """',
            "    # time.sleep(7) inside a comment",
            "    assert label and note",
        )
        real = src("import time", "", "def test_real():", "    time.sleep(1)")
        self.change({"tests/test_doc.py": doc, "tests/test_real.py": real})
        real_row = ("tests/test_real.py", lineno(real, "time.sleep(1)"), "sleep")
        _, plain_out = self.plain()
        self.assertEqual(self.rows(plain_out), {real_row},
                         "scope: today's --check does not list exactly the real sleep")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on a real new sleep, not 1" % code)
        self.assertEqual(self.rows(out), {real_row},
                         "--check --base lists a sleep that sits in a string or a comment as a finding")

    def test_moved_file_with_a_new_fixed_number_exits_1_and_names_the_new_path(self):
        self.base({"hooks/old_waiter.py": BASE_PRODUCT})
        os.makedirs(os.path.join(self.root, "hooks", "moved"))
        self.git("mv", "hooks/old_waiter.py", "hooks/moved/new_waiter.py")
        text = BASE_PRODUCT + "FOO_TIMEOUT = 30\n"
        self.change({"hooks/moved/new_waiter.py": text})
        status = self.git("diff", "--name-status", "-M", "base", "HEAD")
        self.assertRegex(status, r"(?m)^R[0-9]*\thooks/old_waiter\.py\thooks/moved/new_waiter\.py$",
                         "scope: the change is not a rename of hooks/old_waiter.py: %r" % status)
        new = ("hooks/moved/new_waiter.py", lineno(text, "FOO_TIMEOUT = 30"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on a new fixed number in a moved file, not 1" % code)
        self.assertEqual(self.rows(out), {new}, "--check --base does not list the new fixed number at the moved file's new path")
        self.assert_remedy(out, new[0], new[1])


    # Category fixed-number (decision outsider-fixed-numbers): an added line that assigns a number literal to a time
    # or size name, or passes a number literal as timeout=, in a non-test .py file fails --check --base. A
    # limits.limit(...) call passes, a keep marker with a reason passes, an old line passes, a test file is not
    # judged, and a full-tree --check does not fail on it. Each case shows the red on the one new number it adds,
    # then the green beside it, so the case cannot pass by the category being absent.

    def test_added_time_named_literal_in_a_product_file_fails_and_names_file_and_line(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        text = BASE_PRODUCT + "FOO_TIMEOUT = 30\n"
        self.change({"hooks/waiter.py": text})
        self.assertIn("hooks/waiter.py", self.git("diff", "--name-only", "base", "HEAD"),
                      "scope: the change does not add hooks/waiter.py")
        new = ("hooks/waiter.py", lineno(text, "FOO_TIMEOUT = 30"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on an added FOO_TIMEOUT = 30 in a product file, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base does not list the added FOO_TIMEOUT = 30 as fixed-number at its file and line")
        self.assert_remedy(out, new[0], new[1])

    def test_added_timeout_keyword_with_a_literal_fails_and_names_file_and_line(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        text = BASE_PRODUCT + '\n\ndef run():\n    return subprocess.run(["true"], timeout=30)\n'
        self.change({"hooks/waiter.py": text})
        new = ("hooks/waiter.py", lineno(text, "timeout=30"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d on an added timeout=30 in a product file, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base does not list the added timeout=30 as fixed-number at its file and line")
        self.assert_remedy(out, new[0], new[1])

    def test_limit_call_passes_while_a_literal_beside_it_fails(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        literal = "FOO_TIMEOUT = 30\n"
        limited = 'import limits\n\nBAR_TIMEOUT = limits.limit("bash-call-seconds")\n'
        self.change({"hooks/literal_user.py": literal, "hooks/limit_user.py": limited})
        new = ("hooks/literal_user.py", lineno(literal, "FOO_TIMEOUT"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d with an added literal FOO_TIMEOUT = 30, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base does not list exactly the literal: a limits.limit(...) call is listed or the literal is not")

    def test_marked_number_passes_while_an_unmarked_one_beside_it_fails(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        marked = "FOO_TIMEOUT = 30  # time-pinned-ok: display-only cut, no run stops on it\n"
        unmarked = "BAR_TIMEOUT = 30\n"
        self.change({"hooks/marked_user.py": marked, "hooks/unmarked_user.py": unmarked})
        new = ("hooks/unmarked_user.py", lineno(unmarked, "BAR_TIMEOUT"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d with an added unmarked BAR_TIMEOUT = 30, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base lists the marked FOO_TIMEOUT line, or misses the unmarked one")

    def test_old_number_the_branch_did_not_touch_passes_beside_a_new_one(self):
        old = "OLD_TIMEOUT = 30\n"
        self.base({"hooks/old_user.py": old})
        new_text = "NEW_TIMEOUT = 30\n"
        self.change({"hooks/new_user.py": new_text, "hooks/old_user.py": old + "NOTE = 'kept'\n"})
        new = ("hooks/new_user.py", lineno(new_text, "NEW_TIMEOUT"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d with an added NEW_TIMEOUT = 30, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base lists the old OLD_TIMEOUT line the branch did not touch, or misses the new one")

    def test_number_in_a_test_file_is_not_judged_while_a_product_one_fails(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        self.change({"lint/test_waiter.py": "FOO_TIMEOUT = 30\n", "hooks/product_user.py": "BAR_TIMEOUT = 30\n"})
        new = ("hooks/product_user.py", 1, "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(code, 1, "--check --base exits %d with an added product BAR_TIMEOUT = 30, not 1" % code)
        self.assertEqual(self.rows(out), {new},
                         "--check --base judges the test file's FOO_TIMEOUT = 30 as fixed-number, or misses the product one")

    def test_full_tree_check_does_not_fail_on_a_fixed_number_the_branch_adds(self):
        self.base({"hooks/waiter.py": BASE_PRODUCT})
        text = BASE_PRODUCT + "NEW_TIMEOUT = 30\n"
        self.change({"hooks/waiter.py": text})
        new = ("hooks/waiter.py", lineno(text, "NEW_TIMEOUT = 30"), "fixed-number")
        code, out = self.new_mode()
        self.assertEqual(self.rows(out), {new},
                         "scope: --check --base does not list the added number, so the full-tree result below proves nothing")
        plain_code, plain_out = self.plain()
        self.assertEqual(plain_code, 0, "a full-tree --check exits %d on a fixed-number, not 0: %r" % (plain_code, plain_out[-200:]))

    # Fixed-number forms, the scanner's string traps, and the SyntaxWarning. Each case adds its snippet to its own
    # product file beside FIXED_ANCHOR, a line the finder flags today. The anchor is the scope: a run that does not
    # list it proves nothing about the snippet. One repo per case, so a red names one form.

    def shape_run(self, rel, snippet, base_text=BASE_PRODUCT):
        """Adds `snippet` to file `rel` on top of `base_text`, with the anchor, then runs --check --base. Returns
        (the run, the text of `rel` after the change). Scope first: the change adds `rel`, `rel` parses (no UNREAD
        line), and the anchor's line is listed."""
        self.base({rel: base_text})
        text = base_text + snippet
        self.change({rel: text, FIXED_ANCHOR: FIXED_ANCHOR_TEXT})
        self.assertIn(rel, self.git("diff", "--name-only", "base", "HEAD").split(),
                      "scope: the change does not add %s" % rel)
        proc = self.new_run()
        self.assertTrue(proc.stdout.strip(), "--check --base printed no listing: %r" % proc.stderr[-200:])
        self.assertNotIn("UNREAD", proc.stdout,
                         "scope: %s does not parse, so the case proves nothing: %r" % (rel, proc.stdout[-300:]))
        self.assertIn((FIXED_ANCHOR, 1, "fixed-number"), self.rows(proc.stdout),
                      "scope: the anchor line is not listed, so the case proves nothing: %r" % proc.stdout[-300:])
        return proc, text

    def assert_flagged_form(self, rel, snippet, needle, form):
        """Shared step: the line that holds `needle` in the snippet is listed as fixed-number, at its file and line."""
        proc, text = self.shape_run(rel, snippet)
        shape = (rel, lineno(text, needle), "fixed-number")
        self.assertIn(shape, self.rows(proc.stdout),
                      "--check --base does not list %s as fixed-number at its file and line" % form)
        self.assert_remedy(proc.stdout, shape[0], shape[1])

    def assert_clean_form(self, rel, snippet, form, base_text=BASE_PRODUCT):
        """Shared step: the snippet adds no fixed-number row, so the anchor is the only row listed."""
        proc, _ = self.shape_run(rel, snippet, base_text)
        self.assertEqual(self.rows(proc.stdout), {(FIXED_ANCHOR, 1, "fixed-number")},
                         "--check --base lists %s as fixed-number, but it must stay clean" % form)

    def test_fixed_number_form_local_timeout_in_a_function_is_flagged(self):
        self.assert_flagged_form("hooks/form_local.py", "def run():\n    timeout = 30\n    return timeout\n",
                                 "timeout = 30", "a local timeout = 30 in a function")

    def test_fixed_number_form_self_timeout_attribute_is_flagged(self):
        self.assert_flagged_form("hooks/form_attr.py", "class Waiter:\n    def __init__(self):\n        self.timeout = 30\n",
                                 "self.timeout = 30", "self.timeout = 30")

    def test_fixed_number_form_lowercase_poll_s_is_flagged(self):
        self.assert_flagged_form("hooks/form_poll_s.py", "def poll():\n    poll_s = 5\n    return poll_s\n",
                                 "poll_s = 5", "poll_s = 5")

    def test_fixed_number_form_poll_interval_is_flagged(self):
        self.assert_flagged_form("hooks/form_interval.py", "POLL_INTERVAL = 5\n", "POLL_INTERVAL = 5", "POLL_INTERVAL = 5")

    def test_fixed_number_form_cache_ttl_is_flagged(self):
        self.assert_flagged_form("hooks/form_ttl.py", "CACHE_TTL = 3600\n", "CACHE_TTL = 3600", "CACHE_TTL = 3600")

    def test_fixed_number_form_stale_age_is_flagged(self):
        self.assert_flagged_form("hooks/form_age.py", "STALE_AGE = 30\n", "STALE_AGE = 30", "STALE_AGE = 30")

    def test_fixed_number_form_env_read_with_a_literal_default_is_flagged(self):
        self.assert_flagged_form("hooks/form_env.py", 'X_TIMEOUT = int(os.environ.get("X_TIMEOUT", "30"))\n',
                                 "X_TIMEOUT = int(", 'X_TIMEOUT = int(os.environ.get("X_TIMEOUT", "30"))')

    def test_fixed_number_form_conditional_value_of_two_literals_is_flagged(self):
        self.assert_flagged_form("hooks/form_cond.py", "def pick(d):\n    TIMEOUT = 30 if d else 60\n    return TIMEOUT\n",
                                 "TIMEOUT = 30 if d else 60", "TIMEOUT = 30 if d else 60")

    def test_fixed_number_form_positional_wait_argument_is_flagged(self):
        self.assert_flagged_form("hooks/form_wait.py", "def reap(proc):\n    proc.wait(30)\n",
                                 "proc.wait(30)", "proc.wait(30)")

    def test_fixed_number_form_positional_settimeout_argument_is_flagged(self):
        self.assert_flagged_form("hooks/form_settimeout.py", "def dial(sock):\n    sock.settimeout(30)\n",
                                 "sock.settimeout(30)", "sock.settimeout(30)")

    def test_fixed_number_form_function_default_is_flagged(self):
        self.assert_flagged_form("hooks/form_default.py", "def f(timeout=30):\n    return timeout\n",
                                 "def f(timeout=30):", "def f(timeout=30):")

    def test_fixed_number_form_timeout_from_a_module_literal_name_is_flagged(self):
        self.assert_flagged_form("hooks/form_name.py", "BOUND = 30\n\n\ndef reap(proc):\n    proc.communicate(timeout=BOUND)\n",
                                 "timeout=BOUND", "timeout=BOUND, where BOUND = 30 at module level")

    def test_fixed_number_form_timeout_from_a_module_tuple_target_is_flagged(self):
        self.assert_flagged_form("hooks/form_tuple.py",
                                 "LOW, HIGH = 5, 30\n\n\ndef reap(proc):\n    proc.communicate(timeout=HIGH)\n",
                                 "timeout=HIGH", "timeout=HIGH, where LOW, HIGH = 5, 30 at module level")

    def test_fixed_number_control_count_three_stays_clean(self):
        self.assert_clean_form("hooks/ctl_count.py", "def tally():\n    count = 3\n    return count\n", "count = 3")

    def test_fixed_number_control_limit_read_at_module_level_stays_clean(self):
        self.assert_clean_form("hooks/ctl_limit_read.py", 'x = limits.limit("hook-timeout")\n',
                               'x = limits.limit("hook-timeout")')

    def test_fixed_number_control_limit_read_into_a_timeout_name_stays_clean(self):
        self.assert_clean_form("hooks/ctl_limit_local.py",
                               'def wait_hook():\n    timeout = limits.limit("hook-timeout")\n    return timeout\n',
                               'timeout = limits.limit("hook-timeout")')

    def test_fixed_number_control_kept_timeout_with_a_reason_stays_clean(self):
        self.assert_clean_form("hooks/ctl_kept.py", "TIMEOUT = 30  # time-pinned-ok: display only\n",
                               "TIMEOUT = 30 with the keep marker and a reason")

    def test_fixed_number_control_timeout_name_with_a_call_binding_stays_clean(self):
        self.assert_clean_form("hooks/ctl_name_call.py",
                               'BOUND = limits.limit("hook-timeout")\nLATE = 30\nLATE = limits.limit("hook-timeout")\n'
                               "\n\ndef reap(proc):\n    proc.communicate(timeout=BOUND)\n    proc.communicate(timeout=LATE)\n",
                               "timeout=NAME, where a binding of NAME is a limits.limit(...) call")

    def test_fixed_number_control_timeout_name_shadowed_in_the_function_stays_clean(self):
        self.assert_clean_form("hooks/ctl_name_shadow.py",
                               "BOUND = 30\n\n\ndef by_param(proc, BOUND):\n    proc.communicate(timeout=BOUND)\n"
                               '\n\ndef by_local(proc):\n    BOUND = limits.limit("hook-timeout")\n'
                               "    proc.communicate(timeout=BOUND)\n",
                               "timeout=NAME, where a parameter or a local shadows the module name")

    def test_fixed_number_control_timeout_name_of_a_kept_constant_stays_clean(self):
        self.assert_clean_form("hooks/ctl_name_kept.py",
                               "BOUND = 30  # time-pinned-ok: display only\n\n\ndef reap(proc):\n"
                               "    proc.communicate(timeout=BOUND)\n",
                               "timeout=BOUND, where the BOUND = 30 line holds the keep marker and a reason")

    def test_fixed_number_control_unchanged_timeout_line_beside_a_clean_add_stays_clean(self):
        old = BASE_PRODUCT + "\n\ndef wait_old(proc):\n    timeout = 30\n    return timeout\n"
        self.assert_clean_form("hooks/ctl_unchanged.py", "def tally():\n    count = 3\n    return count\n",
                               "count = 3 beside an unchanged timeout = 30", base_text=old)

    def test_fixed_number_scan_marker_inside_a_string_on_the_number_line_does_not_exempt(self):
        self.assert_flagged_form("hooks/scan_string.py", 'X_TIMEOUT = 30; s = "# time-pinned-ok: x"\n',
                                 "X_TIMEOUT = 30", "X_TIMEOUT = 30 with a marker inside a string")

    def test_fixed_number_scan_marker_inside_a_multi_line_string_on_the_number_line_does_not_exempt(self):
        self.assert_flagged_form("hooks/scan_multiline.py", 's = """\n# time-pinned-ok: x"""; X_TIMEOUT = 30\n',
                                 "X_TIMEOUT = 30", "X_TIMEOUT = 30 after a marker inside a triple-quoted string")

    def test_fixed_number_scan_hash_inside_a_string_does_not_end_the_code(self):
        self.assert_flagged_form("hooks/scan_hash.py", 's = "#"; X_TIMEOUT = 30\n',
                                 "X_TIMEOUT = 30", 'X_TIMEOUT = 30 after s = "#"')

    def test_fixed_number_scan_lone_quote_in_a_comment_does_not_break_the_scan(self):
        self.assert_flagged_form("hooks/scan_quote.py", "# don't tune this without the owner\nX_TIMEOUT = 30\n",
                                 "X_TIMEOUT = 30", "X_TIMEOUT = 30 under a comment with a lone quote")

    def test_fixed_number_warn_backslash_d_in_a_product_line_prints_no_syntax_warning(self):
        proc, text = self.shape_run("hooks/warn_product.py", "FOO_TIMEOUT = 30; PAT = '\\d+'\n")
        flagged = ("hooks/warn_product.py", lineno(text, "FOO_TIMEOUT = 30"), "fixed-number")
        self.assertIn(flagged, self.rows(proc.stdout),
                      "scope: the flagged FOO_TIMEOUT line is not listed, so the warning check proves nothing")
        self.assertNotIn("SyntaxWarning", proc.stderr,
                         "--check --base prints a SyntaxWarning for an added '\\d' literal in a product file: %r"
                         % proc.stderr[-300:])

    # scan_python already silences the parse warning for a test file, so this control is green on the old code.
    def test_fixed_number_control_backslash_d_in_a_test_line_prints_no_syntax_warning(self):
        proc, _ = self.shape_run("lint/test_warn_user.py", "PAT = '\\d+'\n")
        self.assertNotIn("SyntaxWarning", proc.stderr,
                         "--check --base prints a SyntaxWarning for an added '\\d' literal in a test file: %r"
                         % proc.stderr[-300:])


class CheckToolBaseModeTest(BaseModeCase):
    def test_a_new_sleep_in_a_check_tool_or_shell_file_fails_and_an_old_one_passes(self):
        old = SH_HEAD + src("sleep 1")
        new = old + src("sleep 2")
        tool = PY_HEAD + src('command(["sleep", WAIT])')
        self.base({"tools/smoke.sh": old})
        self.change({"tools/smoke.sh": new, "bin/screen-check": tool})
        rc, plain_out = self.plain()
        self.assertEqual((rc, self.rows(plain_out)), (1, pinned("tools/smoke.sh", new, ("sleep 1", "sleep"), (
            "sleep 2", "sleep")) | pinned("bin/screen-check", tool, ("command(", "sleep"))),
            "scope: --check does not list the three sleeps")
        code, out = self.new_mode()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.rows(out), pinned("tools/smoke.sh", new, ("sleep 2", "sleep"))
                         | pinned("bin/screen-check", tool, ("command(", "sleep")), out)
        self.assertEqual(self.old_count(out), 1, out)

    def test_a_new_retry_fails_with_the_keep_marker_too_and_an_old_one_passes(self):
        old = src("e2e:", "\tnpx playwright test --retries=2")
        def workflow(attempts, command, before="echo a", after="echo b"):
            return src("jobs:", "  e2e:", "    steps:", "      - run: " + before,
                       "      - uses: nick-fields/retry@v3", "        with:",
                       "          max_attempts: %d" % attempts, "          command: " + command,
                       "      - run: " + after)

        count, put_in, kept = (".github/workflows/%s.yml" % n for n in ("count", "command", "kept"))
        named, noted = (".github/workflows/%s.yml" % n for n in ("named", "noted"))

        def step_with(extra):
            return workflow(3, "npm test").replace("        with:", extra + "\n        with:")
        self.base({"Makefile": old, count: workflow(1, "npm test"), put_in: workflow(3, "npm ci"),
                   kept: workflow(3, "npm test"), named: step_with("        name: old title"),
                   noted: workflow(3, "npm test")})
        text = old + src("\txcodebuild test -retry-tests-on-failure  # time-pinned-ok: flaky")
        plan = src("{", '  "testRepetitionMode" : "retryOnFailure"', "}")
        # a step is new by its own added lines only, not by those of the steps beside it
        self.change({"Makefile": text, "App.xctestplan": plan, count: workflow(3, "npm test"),
                     put_in: workflow(3, "npm test"), kept: workflow(3, "npm test", "echo c", "echo d"),
                     named: step_with("        name: new title"), noted: step_with("        # why")})
        step = workflow(3, "npm test")
        new = {("Makefile", lineno(text, "-retry-tests"), "retry"),
               ("App.xctestplan", lineno(plan, "testRepetitionMode"), "retry"),
               (count, lineno(step, "nick-fields/retry"), "retry"),
               (put_in, lineno(step, "nick-fields/retry"), "retry")}
        code, out = self.new_mode()
        self.assertEqual(self.rows(out), new, "--check --base does not list exactly the added retries: " + out)
        self.assertEqual(code, 1, "--check --base exits %d on an added retry, not 1" % code)
        self.assertEqual(self.old_count(out), 4, "--check --base does not count the four untouched retries as old")
        self.assertIn("time-pinned-ok does not keep a retry", out,
                      "the retry remedy does not say that the keep marker keeps no retry")


class HangRemedyAndBinTest(BaseModeCase):
    """A new total-time limit on a subprocess is sent to the shared hang stop, in a bin/ Python script too (decision hang-stop)."""

    CALL = src("import subprocess", "", "def read():", '    return subprocess.run(["git", "log"], timeout=30)')
    SCRIPT = "#!/usr/bin/env python3\n" + CALL

    def test_the_fixed_number_remedy_names_the_hang_helper(self):
        self.base({"hooks/a.py": "x = 1\n"})
        self.change({"hooks/a.py": self.CALL})
        code, out = self.new_mode()
        self.assertEqual(code, 1, out)
        self.assertIn("_nowindow.run_until_hang", out, "the remedy does not name the shared hang stop")

    def test_a_new_limit_in_a_bin_python_script_fails_and_a_bin_shell_script_is_not_read(self):
        self.base({"bin/tool": "#!/usr/bin/env python3\nx = 1\n", "bin/shell": "#!/bin/sh\n:\n", "bin/bare": "a list\n"})
        self.change({"bin/tool": self.SCRIPT, "bin/shell": "#!/bin/sh\nTIMEOUT=30\n", "bin/bare": "com.apple bar baz\n"})
        code, out = self.new_mode()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.rows(out), {("bin/tool", lineno(self.SCRIPT, "timeout=30"), "fixed-number")}, out)
        self.assertIn("0 unread", out, "a bin/ file with no shebang line was read as Python: " + out)


# A UI wait with its own number (step:ui-waits-end-on-hangs-only). The owner, 16:20 CST Dec 27, 2026: "why the
# hell is there a stringent time check like this ? did i ever permit that". Such a wait is `ui-wait`, not `wait-cap`.

UI_HEAD = ("import XCTest", "final class FlowTests: XCTestCase {", "    let app = XCUIApplication()",
           "    func testFlow() async {")


def ui_src(*body, head=UI_HEAD):
    return src(*head, *body, "    }", "}")


def listed(out, path):
    """(line, category) of each finding of path, in order and with repeats, so a wait listed twice shows."""
    return sorted((f["line"], f["category"]) for f in out["findings"] if f["path"] == path)


def ui_rows(text, *needles):
    return sorted((lineno(text, needle), "ui-wait") for needle in needles)


class UIWaitTest(FinderCase):
    PATH = "AppUITests/FlowTests.swift"

    def test_each_wait_form_with_its_own_bound_is_listed_once_as_ui_wait(self):
        text = ui_src(
            "        let limit = 5",
            '        app.buttons["a"].waitForExistence(timeout: 10)',
            '        app.buttons["b"].waitForNonExistence(timeout: 10)',
            "        wait(for: [c], timeout: 10)",
            "        XCTWaiter().wait(for: [d], timeout: 10)",
            "        await fulfillment(of: [e], timeout: 10)",
            '        app.buttons["f"].waitForExistence(timeout: limit)',
            "        wait(for: [g], timeout: limit)",
            '        app.buttons["h"].waitForExistence(timeout: 2 + 3)',
            '        app.buttons["i"].waitForNonExistence(timeout: UIWait.hang * 2)',
            "        XCTWaiter().wait(for: [j], timeout: UIWait.hang + 1)",
            '        app.buttons["k"].waitForExistence(',
            "            timeout: 10)",
            '        app.buttons["l"].waitForNonExistence(',
            "            timeout: limit)",
            "        wait(for: [m],",
            "             timeout: 10)",
            "        XCTWaiter().wait(for: [n],",
            "                         timeout: 10)",
            "        await fulfillment(of: [o],",
            "                          timeout: 10)",
        )
        self.put(self.PATH, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        want = ui_rows(text, *('buttons["%s"]' % c for c in "abfhikl"),
                       *("[%s]" % c for c in "cdegjmno"))
        self.assertEqual(listed(out, self.PATH), want, "each wait with its own bound is not one ui-wait finding")
        self.assertEqual(out["counts"].get("ui-wait"), len(want), "ui-wait has no count of its own")
        self.assertEqual((out["counts"]["wait-cap"], code), (0, 1), "a ui-wait is still counted as wait-cap")

    def test_the_shared_hang_bound_alone_is_no_ui_wait(self):
        text = ui_src(
            '        app.buttons["a"].waitForExistence(timeout: UIWait.hang)',
            '        app.buttons["b"].waitForNonExistence(timeout: UIWait.hang)',
            "        wait(for: [c], timeout: UIWait.hang)",
            "        XCTWaiter().wait(for: [d], timeout: UIWait.hang)",
            "        await fulfillment(of: [e], timeout: UIWait.hang)",
            '        app.buttons["f"].waitForExistence(',
            "            timeout: UIWait.hang",
            "        )",
            "        // waitForExistence(timeout: 3) in a comment",
            '        let s = "wait(for: [e], timeout: 9)"',
            "        wait(for: [own], timeout: 4)",
        )
        self.put(self.PATH, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual([row for row in listed(out, self.PATH) if row[1] == "ui-wait"], ui_rows(text, "[own]"),
                         "a wait on UIWait.hang alone is a ui-wait, or the one with its own bound is not")

    def test_xcui_named_only_in_a_comment_or_a_string_keeps_wait_cap(self):
        # A control: today's reading.
        wait = "        wait(for: [exp], timeout: 5)"
        files = {
            "AppTests/CommentTests.swift": ("// drives no XCUIApplication", "/* XCUIElement */"),
            "AppTests/StringTests.swift": ('let a = "XCUIApplication"', 'let b = "// /* XCUIElement"'),
            "AppTests/TripleTests.swift": ('let c = """', "// XCUIApplication", "/* XCUIElement", '"""'),
            "AppTests/QuoteTests.swift": ("// Don't use XCUIApplication here",),
        }
        for path, lines in files.items():
            self.put(path, src("import XCTest", *lines, wait))
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual({path: [cat for _, cat in listed(out, path)] for path in files},
                         {path: ["wait-cap"] for path in files},
                         "XCUI in a comment or a string changed the reading of a wait")

    def test_xcui_in_code_after_comment_openers_in_strings_is_read(self):
        text = src(
            'let u = "http://a.test/"',
            'let s = "/* not a comment"',
            'let doc = """',
            "/* still text",
            '"""',
            "// Don't stop here",
            "let app = XCUIApplication()",
            "func f() { wait(for: [exp], timeout: 5) }",
        )
        path = "AppTests/FlowTests.swift"
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(listed(out, path), ui_rows(text, "wait(for: [exp]"),
                         "XCUI in code after a comment opener in a string is missed")

    def test_an_element_wait_is_a_ui_wait_in_a_file_that_names_no_xcui(self):
        path = "AppTests/ScreenTests.swift"
        text = ui_src(
            '        app.buttons["a"].waitForExistence(timeout: 10)',
            '        app.buttons["b"].waitForNonExistence(timeout: 10)',
            '        app.buttons["c"].waitForExistence(timeout: UIWait.hang)',
            '        app.buttons["d"].waitForNonExistence(timeout: UIWait.hang)',
            head=("import XCTest", "final class ScreenTests: AppCase {", "    func testScreen() {"),
        )
        self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual([row for row in listed(out, path) if row[1] == "ui-wait"],
                         ui_rows(text, 'buttons["a"]', 'buttons["b"]'),
                         "an element wait with its own number, in a file with no XCUI, is not the one ui-wait")

    def test_an_expectation_wait_under_a_uitests_folder_is_a_ui_wait_with_no_xcui(self):
        text = src(
            "import XCTest",
            "func f() async {",
            "    wait(for: [a], timeout: 5)",
            "    XCTWaiter().wait(for: [b], timeout: 5)",
            "    await fulfillment(of: [c], timeout: 5)",
            "}",
        )
        ui, unit = "AppUITests/Screens/Flow.swift", ("AppTests/LoadTests.swift", "AppTests/FlowUITests.swift")
        for path in (ui,) + unit:
            self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "a fixture is not read")
        rows = {path: [cat for _, cat in listed(out, path)] for path in (ui,) + unit}
        self.assertEqual(rows, {ui: ["ui-wait"] * 3, unit[0]: ["wait-cap"] * 3, unit[1]: ["wait-cap"] * 3},
                         "the folder does not decide the reading of an expectation wait")

    def test_a_helper_that_forwards_a_bound_is_judged_by_its_default(self):
        helpers = []
        for name, default in (("appears", "UIWait.hang"), ("soon", "5"), ("later", "UIWait.hang * 2")):
            helpers += [
                "    func %s(_ e: XCUIElement, timeout: TimeInterval = %s) -> Bool {" % (name, default),
                "        e.waitForExistence(timeout: timeout) // in %s" % name,
                "    }",
            ]
        # Two requirements with no body, before the class: neither may take the class's braces as its own.
        text = src("import XCTest", "protocol Screen {",
                   "    func tap(_ id: String, timeout: TimeInterval)",
                   "    func settle(timeout: TimeInterval)",
                   "}", "class Flow: XCTestCase {", *helpers, "}")
        self.put(self.PATH, text)
        proc = run(self.root, "--json")
        self.assertNotIn("Traceback", proc.stderr, "the finder crashed: " + proc.stderr[-200:])
        out = json.loads(proc.stdout)
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual([row for row in listed(out, self.PATH) if row[1] == "ui-wait"],
                         ui_rows(text, "// in soon", "// in later"),
                         "a forwarded UIWait.hang default is a ui-wait, or another default is not")

    def test_a_requirement_with_no_body_lends_no_parameter_to_a_later_function(self):
        # Swift takes no default on a requirement. The fixture gives one, so that a lent parameter shows.
        # `timeout` in `open` is inherited, so no declaration in this file hides the lent one.
        text = src(
            "import XCTest",
            "protocol Screen {",
            "    func settle(timeout: TimeInterval = UIWait.hang)",
            "}",
            "class Flow: XCTestCase {",
            "    func open(_ e: XCUIElement) {",
            "        e.waitForExistence(timeout: timeout)",
            "    }",
            "}",
        )
        self.put(self.PATH, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "the fixture is not read")
        self.assertEqual(listed(out, self.PATH), ui_rows(text, "e.waitForExistence"),
                         "a function with no body lent its parameter to a later function")

    def test_the_file_uiwait_swift_has_no_ui_wait(self):
        text = ui_src('        app.buttons["a"].waitForExistence(timeout: 5)')
        for path in ("AppUITests/UIWait.swift", "AppUITests/MyUIWait.swift"):
            self.put(path, text)
        code, out = self.report()
        self.assertEqual(out["unread"], [], "a fixture is not read")
        self.assertEqual([cat for _, cat in listed(out, "AppUITests/MyUIWait.swift")], ["ui-wait"],
                         "a file whose name only ends in UIWait.swift is not judged")
        self.assertNotIn("ui-wait", [cat for _, cat in listed(out, "AppUITests/UIWait.swift")],
                         "UIWait.swift itself is listed as ui-wait")

    def test_the_file_uiwait_swift_holds_no_own_bound(self):
        text = src(
            "func poll() {",
            "    let started = ProcessInfo.processInfo.systemUptime",
            "    repeat { step() } while !a && ProcessInfo.processInfo.systemUptime - started < 60",
            "    while !b && ProcessInfo.processInfo.systemUptime - started < 60 {",
            "        step()",
            "    }",
            "}",
        )
        for path in ("AppUITests/UIWait.swift", "AppUITests/MyUIWait.swift"):
            self.put(path, text)
        _, out = self.report()
        own = {(f["path"], f["line"]) for f in out["findings"] if f.get("own_bound")}
        self.assertEqual(own, {("AppUITests/MyUIWait.swift", 3), ("AppUITests/MyUIWait.swift", 4)},
                         "UIWait.swift is marked own_bound, or the file beside it is not")

    def test_check_exits_as_today_with_only_ui_waits(self):
        self.put(self.PATH, ui_src('        app.buttons["a"].waitForExistence(timeout: 5)'))
        proc = run(self.root, "--check", "--json")
        out = json.loads(proc.stdout)
        self.assertEqual([f["category"] for f in out["findings"]], ["ui-wait"], "scope: no ui-wait is listed")
        self.assertEqual(proc.returncode, 0, "--check fails on a ui-wait (exit %d)" % proc.returncode)


class UIWaitBaseTest(BaseModeCase):
    def test_check_base_passes_a_new_ui_wait(self):
        self.base({"hooks/a.py": "x = 1\n"})
        self.change({"AppUITests/FlowTests.swift": ui_src('        app.buttons["a"].waitForExistence(timeout: 5)')})
        _, plain = self.report()
        self.assertEqual([cat for _, _, cat in FinderCase.rows(self, plain)], ["ui-wait"], "scope: no ui-wait is listed")
        code, out = self.new_mode()
        self.assertEqual(code, 0, "--check --base fails on a new ui-wait (exit %d)" % code)
        self.assertIn("ui-wait 1", out.splitlines()[-1], "the --check --base summary does not name the ui-wait")


# ---- a test retry is the category `retry` (decision test-practices, P6) ----------------------------

class RetryTest(FinderCase):
    """A retry reruns a failed test until it passes, in a runner config, a workflow, a Makefile or a script. A
    retry of anything else is not one."""

    def retry_rows(self):
        _, out = self.report()
        return {(f["path"], f["line"]) for f in out["findings"] if f["category"] == "retry"}

    def assert_listed(self, rel, text, *needles):
        self.put(rel, text)
        self.assertEqual(self.retry_rows(), {(rel, lineno(text, n)) for n in needles},
                         "the retry in %s is not listed as `retry`, line for line" % rel)

    def assert_each(self, files):
        """`files` is {path: (text, needle...)}. Every needle's line is listed, and no other line."""
        for rel, (text, *_) in files.items():
            self.put(rel, text)
        self.assertEqual(self.retry_rows(),
                         {(rel, lineno(text, n)) for rel, (text, *needles) in files.items() for n in needles},
                         "the retries in these files are not listed as `retry`, line for line")

    def assert_clean(self, files, why):
        for rel, text in files.items():
            self.put(rel, text)
        self.assertEqual(self.retry_rows(), set(), why + " is listed as a test retry")

    def test_retries_with_a_colon_in_a_runner_config(self):
        self.assert_each({
            "app/playwright.config.ts": (src("export default defineConfig({", "  retries: 2,", "});"), "retries: 2"),
            "vitest.config.ts": (src("export default defineConfig({", "  test: { retry: 2 },", "});"), "retry: 2"),
            "e2e.config.ts": (src('import { defineConfig } from "@playwright/test";',
                                  "export default defineConfig({ retries: 3 });"), "retries: 3"),
            "cypress.config.js": (src("module.exports = {", "  retries: { runMode: 2, openMode: 0 },", "};"),
                                  "runMode"),
            "web/vitest.workspace.ts": (src('import { defineWorkspace } from "vitest/config";',
                                            "export default defineWorkspace([{ test: { retry: 4 } }]);"), "retry: 4"),
        })

    def test_retries_that_are_zero_on_one_branch_only(self):
        self.assert_listed("playwright.config.ts", src(
            "export default defineConfig({",
            "  retries: process.env.CI ? 2 : 0,",
            "});",
        ), "retries:")

    def test_retries_with_an_equals_sign_in_a_runner_config(self):
        self.assert_listed(".config/nextest.toml", src("[profile.ci]", "retries = 2"), "retries = 2")

    def test_retry_times_call(self):
        self.assert_each({
            "tests/flaky.test.js": (src("jest.retryTimes(3);", 'test("loads", () => {});'), "retryTimes"),
            "jest.setup.js": (src("jest.retryTimes(3);"), "retryTimes"),
            "support/setup-after-env.ts": (src("jest.retryTimes(2);"), "retryTimes"),
            "e2e/load.spec.ts": (src(
                'import { test } from "@playwright/test";',
                "test.describe.configure({ retries: 2 });",
            ), "describe.configure"),
            "e2e/save.spec.ts": (src(
                'import { test } from "./fixtures";',
                'const glob = "**/*"; // Don\'t stop here',
                "test.describe.configure({",
                '  mode: "serial",',
                "  retries: 1,",
                "});",
            ), "retries: 1"),
        })

    def test_a_retry_in_the_options_of_a_vitest_test(self):
        self.assert_each({
            "web/load.test.ts": (src(
                'import { it } from "vitest";',
                'const banner = `',
                '  it("in a template", { retry: 9 }, fn);',
                '`;',
                '// it("in a comment", { retry: 9 }, fn);',
                'const client = makeClient({ retry: 9 });',
                "const note = \"Don't /* stop\";",
                'it("loads // all", { retry: 2 }, async () => {});',
                'it("saves", async () => {}, { retry: 3 });',
                'test.each<Case>(rows)("x %s", { retry: 5 }, fn);',
                'it<Ctx>("typed", { retry: 6 }, fn);',
                'it<Map<string, Ctx>>("nested", { retry: 7 }, fn);',
                'it.each`a | b`("tagged $a", { retry: 8 }, fn);',
                'test.for(rows)("for %s", { retry: 10 }, fn);',
                'it.skipIf(isCi)("skip", { retry: 11 }, fn);',
                'describe.runIf(isCi)("run", { retry: 12 }, fn);',
                'it.each(rows)("plain %s", { retry: 13 }, fn);',
                'it<Ctx>("typed once", { retry: 0 }, fn);',
                'const few = it < limit && count > (9);',
                'it("sends", {',
                '  retry: 4,',
                '}, async () => {});',
                'it("once", { retry: 0 }, async () => {});',
                'it("calls", async () => {',
                '  await client.get("/x", { retry: 9 });',
                '});',
            ), "retry: 2", "retry: 3", "retry: 4", "retry: 5", "retry: 6", "retry: 7", "retry: 8", "retry: 10",
                "retry: 11", "retry: 12", "retry: 13"),
        })

    def test_retry_tests_on_failure_switch_in_a_workflow(self):
        self.assert_listed(".github/workflows/ui.yml", src(
            "jobs:",
            "  ui:",
            "    env:",
            "      UI_TEST: xcodebuild test-without-building -retry-tests-on-failure",
        ), "UI_TEST:")

    def test_test_iterations_above_one_in_a_makefile(self):
        self.assert_listed("Makefile", src(
            "ui-test:",
            "\txcodebuild test -scheme App -test-iterations 2",
        ), "-test-iterations")

    def test_iterations_that_retry_on_failure_in_a_script(self):
        self.assert_listed("scripts/ui.sh", SH_HEAD + src(
            "xcodebuild test -test-iterations 3 -retry-tests-on-failure",
        ), "-test-iterations")

    def test_reruns_switch_in_a_script(self):
        self.assert_each({
            "scripts/ci-test.sh": (SH_HEAD + src("python3 -m pytest --reruns 2 tests"), "--reruns"),
            "scripts/e2e.sh": (SH_HEAD + src("npx playwright test --retries 2"), "--retries"),
            ".github/workflows/e2e.yml": (src("jobs:", "  e2e:", "    steps:",
                                              "      - run: npx playwright test --retries=2"), "--retries=2"),
            "Makefile": (src("e2e:", "\tnpx vitest run --retry 2"), "--retry 2"),
            ".github/workflows/unit.yml": (src("jobs:", "  unit:", "    steps:",
                                               "      - run: npx vitest run --retry=2"), "--retry=2"),
            "package.json": (src("{", '  "scripts": { "test": "vitest run --retry 2" }', "}"), "--retry 2"),
            "split.mk": (src("e2e:", "\tnpx playwright test \\", "\t\t--retries=2"), "--retries=2"),
            ".github/workflows/setup.yml": (src(
                "jobs:", "  e2e:", "    steps:",
                "      - run: pip install playwright && playwright test --retries=2"), "--retries=2"),
            ".github/workflows/grep.yml": (src(
                "jobs:", "  e2e:", "    steps:",
                '      - run: playwright test --grep "a;b" --retries=2',
                '      - run: playwright test --grep "@a && @b" --retries=2',
                "      - run: playwright test --shard=$(cat s | head -1) --retries=2",
                '      - run: playwright test --grep "curl|wget" --retries=2'),
                '"a;b"', "@a && @b", "--shard=", '"curl|wget"'),
            # a folded block is one command; a literal block's lines and the next step are not
            ".github/workflows/folded.yml": (src(
                "jobs:", "  e2e:", "    steps:",
                "      - run: >",
                "          npx playwright test",
                "          --retries=2",
                "      - name: unit",
                "        run: >-",
                "          npx playwright test",
                "          --retries=3",
                "      - run: >+",
                "          npx playwright test",
                "          --retries=4",
                "      - run: >2",
                "          npx playwright test",
                "          --retries=7",
                "      - run: >2-",
                "          npx playwright test",
                "          --retries=8",
                "      - run: &a >",
                "          npx playwright test",
                "          --retries=9",
                "      - run: ./sync-tool --retries=5",
                "      - run: |",
                "          npx playwright test",
                "          ./sync-tool --retries=6"),
                "--retries=2", "--retries=3", "--retries=4", "--retries=7", "--retries=8", "--retries=9"),
            "scripts/venv.sh": (SH_HEAD + src('"${VENV}/bin/pytest" --retries 2'), "--retries 2"),
            "plugin.mk": (src("unit:", "\tpytest --retries 2"), "pytest --retries"),
            ".github/workflows/pip.yml": (src("jobs:", "  e2e:", "    steps:",
                                              "      - run: $(PIP) install --retries=5 pytest"),),
        })

    def test_retries_on_a_package_script_run(self):
        self.assert_listed(".github/workflows/npm.yml", src(
            "jobs:", "  e2e:", "    steps:",
            "      - run: npm run e2e -- --retries=2",
            "      - run: npm test -- --retry=3",
            "      - run: npm --prefix app test -- --retries=4",
            "      - run: npm --prefix app run e2e -- --retries=5",
            "      - run: pnpm --filter web test --retries=6",
            "      - run: npm run -w web e2e -- --retries=7",
            "      - run: yarn workspace web e2e --retries=8",
            "      - run: npm --prefix app run build -- --retries=9",
            "      - run: pnpm --filter web build --retries=9",
            "      - run: npm run -w web build -- --retries=9",
            "      - run: yarn workspace web build --retries=9",
            "      - run: pnpm --filter e2e build --retries=10",
            "      - run: npm --prefix test run build -- --retries=11",
            "      - run: npm run -w e2e build -- --retries=12",
            "      - run: pnpm -C tests build --retries=13",
            "      - run: pnpm --filter e2e test --retries=14",
            "      - run: pnpm -w test --retries=15",
            "      - run: pnpm -w e2e --retries=16",
            "      - run: pnpm -w build --retries=9",
            "      - run: npm -w web test --retries=17",
            "      - run: npm -w e2e build --retries=18",
        ), "--retries=2", "--retry=3", "--retries=4", "--retries=5", "--retries=6", "--retries=7", "--retries=8",
             "--retries=14", "--retries=15", "--retries=16", "--retries=17")

    def test_a_test_command_run_again_when_it_fails(self):
        self.assert_listed("Makefile", src("test:", "\tnpm test || npm test"), "||")

    def test_a_retry_action_round_a_test_command(self):
        text = src("jobs:", "  e2e:", "    steps:",
                   "      - uses: nick-fields/retry@v3",
                   "        with:",
                   "          max_attempts: 3",
                   "          command: npm test")
        self.put(".github/workflows/again.yml", text)
        self.assertIn(self.retry_rows(), [{(".github/workflows/again.yml", lineno(text, n))}
                                          for n in ("nick-fields/retry", "command:")],
                      "a retry action round a test command is not listed once, at its `uses:` or `command:` line")
        flagged = text.replace("npm test", "npm --prefix app test")
        self.put(".github/workflows/again.yml", flagged)
        self.put(".github/workflows/built.yml", text.replace("npm test", "npm --prefix app run build"))
        self.assertIn(self.retry_rows(), [{(".github/workflows/again.yml", lineno(flagged, n))}
                                          for n in ("nick-fields/retry", "command:")],
                      "a retry action round `npm --prefix app test` is not the one retry listed")

    def test_the_docstring_names_each_blind_spot(self):
        with open(MODULE, encoding="utf-8") as f:
            doc = ast.get_docstring(ast.parse(f.read()))
        spots = doc.partition("Test retries, read apart")[2].partition("Blind spots")[2].split("\n\n")[0]
        spots = " ".join(spots.split())
        forms = (r"if ! npm test", r"npm test \|\| \{", r"shell loop", r"--rerun-fails", r"NEXTEST_RETRIES", r"number_of_retries", r"\bvite\b",
                 r"mark\.flaky", r"npm test \|\| \(sleep", r"\$ARGS")
        self.assertEqual([p for p in forms if not re.search(p, spots)], [],
                         "the docstring's Blind spots does not name these forms that are left out")

    def test_a_switch_as_a_list_item_in_a_script_that_starts_the_runner(self):
        self.assert_each({
            "scripts/run-ui.py": (src(
                "import subprocess",
                "",
                'subprocess.run(["npx", "playwright", "test", "--retries=2"], check=True)',
            ), "--retries=2"),
            "scripts/ios.py": (src(
                "import subprocess",
                "",
                'ARGS = ["xcodebuild", "test", "-retry-tests-on-failure"]',
                "subprocess.run(ARGS, check=True)",
            ), "-retry-tests-on-failure"),
            "scripts/e2e.mjs": (src(
                'import { spawnSync } from "node:child_process";',
                'spawnSync("npx", ["playwright", "test", "--retries=2"], { stdio: "inherit" });',
            ), "--retries=2"),
            "scripts/unit.mjs": (src(
                'import { spawnSync } from "node:child_process";',
                'spawnSync("npx", ["vitest", "run", "--retry=2"], { stdio: "inherit" });',
            ), "--retry=2"),
        })

    def test_a_retry_repetition_mode_in_an_xctestplan(self):
        self.assert_listed("App/App.xctestplan", src(
            "{",
            '  "defaultOptions" : {',
            '    "maximumTestRepetitions" : 3,',
            '    "testRepetitionMode" : "retryOnFailure"',
            "  },",
            '  "version" : 1',
            "}",
        ), "testRepetitionMode")

    def test_reruns_switch_in_a_pytest_config(self):
        self.assert_each({
            "pytest.ini": (src("[pytest]", "addopts = --reruns=3"), "--reruns"),
            "pyproject.toml": (src("[tool.pytest.ini_options]", 'addopts = ["--reruns", "2"]'), "--reruns"),
            "tox.ini": (src("[pytest]", 'addopts = ["--reruns", "2"]'), "--reruns"),
            "api/pyproject.toml": (src("[tool.pytest.ini_options]", "addopts = [", '    "-q",',
                                       '    "--reruns",', '    "2",', "]"), "--reruns"),
        })

    def test_flaky_mark_with_reruns(self):
        self.assert_listed("tests/test_load.py", src(
            "import pytest",
            "",
            "@pytest.mark.flaky(reruns=3)",
            "def test_load():",
            "    assert True",
        ), "mark.flaky")

    def test_flaky_decorator_from_the_flaky_package(self):
        self.assert_listed("tests/test_save.py", src(
            "from flaky import flaky",
            "",
            "@flaky",
            "def test_save():",
            "    assert True",
        ), "@flaky")

    def test_comment_openers_and_a_lone_quote_do_not_hide_a_retry(self):
        files = {
            "playwright.config.ts": (src(
                "const banner = `",
                "  /* not a comment",
                "`;",
                "export default { use: { baseURL: 'http://x' }, retries: 1 };",
            ), "retries: 1"),
            ".github/workflows/ui.yml": (src(
                "jobs:",
                "  ui:",
                "    steps:",
                "      - name: Don't stop",
                '        run: echo "# ui" && xcodebuild test -retry-tests-on-failure',
            ), "run: echo"),
            "Makefile": (src("e2e:", '\tplaywright test --grep "a|b" --retries=2'), '"a|b"'),
        }
        for rel, (text, _) in files.items():
            self.put(rel, text)
        self.assertEqual(self.retry_rows(), {(rel, lineno(t, n)) for rel, (t, n) in files.items()},
                         "a comment opener in a string, a template literal or a lone quote hides a retry")

    def test_check_fails_on_a_retry(self):
        files = {
            "playwright.config.ts": (src("export default { retries: 2 }; // time-pinned-ok: flaky on CI"),
                                     "retries"),
            "Makefile": (src("ui:", "\txcodebuild test -retry-tests-on-failure  # time-pinned-ok: flaky"),
                         "-retry-tests"),
            "tests/test_load.py": (src("import pytest", "",
                                       "@pytest.mark.flaky(reruns=3)  # time-pinned-ok: flaky",
                                       "def test_load():", "    assert True"), "mark.flaky"),
        }
        self.assert_each(files)  # the keep marker holds no retry
        proc = run(self.root, "--check")
        self.assertEqual(proc.returncode, 1, "--check does not fail on a test retry: " + proc.stdout)

    def test_zero_retries_and_one_iteration_are_clean(self):
        self.assert_clean({
            "playwright.config.ts": src("export default { retries: 0 };"),
            ".config/nextest.toml": src("[profile.ci]", "retries = 0"),
            "Makefile": src("ui-test:", "\txcodebuild test -scheme App -test-iterations 1"),
            "vitest.config.ts": src("export default { test: { retry: 0 } };"),
            "jest.config.ts": src("export default { retries: 0 as const };"),
            "cypress.config.js": src("module.exports = { retries: { runMode: 0, openMode: 0 } };"),
            "jest.setup.js": src("jest.retryTimes(0);"),
            ".github/workflows/once.yml": src("jobs:", "  e2e:", "    steps:",
                                              "      - uses: nick-fields/retry@v3",
                                              "        with:",
                                              "          max_attempts: 1",
                                              "          command: npm test"),
            "pyproject.toml": src("[tool.pytest.ini_options]", 'addopts = ["--reruns", "0"]'),
            "package.json": src("{", '  "scripts": { "test": "vitest run --retry=0" }', "}"),
            "api/pyproject.toml": src("[tool.pytest.ini_options]", "addopts = [", '    "--reruns",', '    "0",', "]"),
            "web/pyproject.toml": src("[tool.pytest.ini_options]", "addopts = [", '    "-n",', '    "2",', "]"),
            "e2e/load.spec.ts": src("test.describe.configure({ retries: 0 });"),
            ".github/workflows/e2e.yml": src("jobs:", "  e2e:", "    steps:",
                                             "      - run: npx playwright test --retries=0"),
            "scripts/run-ui.py": src("import subprocess", "",
                                     'subprocess.run(["npx", "playwright", "test", "--retries=0"])'),
        }, "a retry count of 0, or one iteration,")

    def test_a_stress_run_that_repeats_a_test_to_find_a_flake_is_clean(self):
        self.assert_clean({
            "Makefile": src("stress:", "\tnpx playwright test --repeat-each=20",
                            "\txcodebuild test -test-iterations 20 -run-tests-until-failure"),
            "App/Stress.xctestplan": src('{ "defaultOptions" : { "testRepetitionMode" : "untilFailure" } }'),
            ".github/workflows/stress.yml": src("jobs:", "  stress:", "    steps:", "      - run: >",
                                                "          xcodebuild test -test-iterations 20",
                                                "          -run-tests-until-failure"),
        }, "a stress run")

    def test_a_comment_is_clean(self):
        self.assert_clean({
            ".github/workflows/ui.yml": src("# -retry-tests-on-failure runs a failed test once more", "on: push"),
            "Makefile": src("# never pytest --reruns 2", "test:", "\tpytest"),
            "scripts/ci-test.sh": SH_HEAD + src("pytest tests  # no -test-iterations 3 here"),
            "playwright.config.ts": src("// retries: 2", "/* retries: 3 */", "export default {};"),
            "tests/test_load.py": src("# @pytest.mark.flaky(reruns=3)", "def test_load():", "    assert True"),
            "e2e/load.spec.ts": src("// test.describe.configure({ retries: 2 });"),
            "jest.setup.js": src("// jest.retryTimes(3)", 'const note = "jest.retryTimes(3)";'),
            "scripts/run-ui.py": src('"""Never add "--retries=2" here."""', "import subprocess", "",
                                     '# subprocess.run(["npx", "playwright", "test", "--retries=2"])',
                                     'subprocess.run(["npx", "playwright", "test"])'),
            "scripts/e2e.mjs": src('// spawnSync("npx", ["playwright", "test", "--retries=2"]);',
                                   'spawnSync("npx", ["playwright", "test"]);'),
        }, "a comment")

    def test_a_retry_spelled_in_a_string_of_a_test_is_clean(self):
        self.assert_clean({
            "tests/test_argv.py": src('ARGV = ["xcodebuild", "-retry-tests-on-failure", "-test-iterations", "3"]',
                                      'CONFIG = """', "retries = 4", '"""'),
            "tests/fixture.test.ts": src("const config = `", "  retries: 2,", "  // jest.retryTimes(3)", "`;",
                                         "const note = 'jest.retryTimes(3)';"),
            "tests/configure.test.ts": src("const spec = `", "  test.describe.configure({ retries: 2 });", "`;"),
            "tests/test_string.sh": SH_HEAD + src("echo 'npx playwright test --retries=2'",
                                                  'check "pytest --reruns 2"'),
            "tests/test_heredoc.sh": SH_HEAD + src("cat > Makefile <<'EOF'", "\tpytest --reruns 2", "EOF"),
        }, "text in a string of a test")

    def test_a_retry_after_header_is_clean(self):
        self.assert_clean({
            "scripts/ci-test.sh": SH_HEAD + src('grep -i "^retry-after:" headers.txt'),
            "tests/limit.test.ts": src('const headers = { "retry-after": "5" };'),
        }, "a retry-after header")

    def test_a_network_retry_of_a_download_is_clean(self):
        self.assert_clean({
            "Makefile": src("wait:", "\tcurl -sf --retry 20 --retry-connrefused --retry-delay 1 http://127.0.0.1/x"),
            ".github/workflows/get.yml": src("jobs:", "  get:", "    steps:",
                                             "      - run: curl -fsS --retry 3 https://example.invalid/x"),
            "scripts/check-tools.sh": SH_HEAD + src("curl -fsSL --retry 3 -o x.zip https://example.invalid/x.zip"),
            "scripts/get.py": src("import subprocess", "", 'subprocess.run(["yt-dlp", "--retries=3", URL])'),
            "tests/client.test.ts": src("const client = makeClient({ retries: 3 });"),
            "deps.mk": src("deps:", "\tpip install --retries 10 playwright",
                           "\tuv pip install --retries 5 playwright",
                           "\tnpm install --retries 5 vitest",
                           "\tcurl -fsS --retry 5 -o vitest.tgz https://example.invalid/vitest.tgz"),
            ".github/workflows/deps.yml": src("jobs:", "  deps:", "    steps:",
                                              "      - run: python3 -m pip install --retries 10 playwright",
                                              "      - run: npm ci || npm ci",
                                              "      - uses: nick-fields/retry@v3",
                                              "        with:",
                                              "          max_attempts: 3",
                                              "          command: npm ci"),
            "scripts/deps.py": src("import subprocess", "",
                                   'subprocess.run(["pip", "install", "--retries", "10", "playwright"])',
                                   'subprocess.run(["npx", "playwright", "test"])'),
            "tools.mk": src("tools:", "\tpython -m pip --timeout 60 install --retries 10 playwright",
                            "\tpip download --retries 10 playwright",
                            "\tnpm --prefix web install --retries 5 vitest",
                            "\tyarn global add --retries 5 playwright",
                            "\tpip install --retries 10 pytest-retry"),
            "scripts/venv-deps.sh": SH_HEAD + src('"$PIP" install --retries 10 pytest',
                                                  '"${VENV}/bin/pip" install --retries 10 playwright'),
            "scripts/deps.mjs": src('import { spawnSync } from "node:child_process";',
                                    'spawnSync("npm", ["install", "--retries", "5", "vitest"]);'),
            "scripts/push.py": src("import subprocess", "",
                                   'subprocess.run(["pip", "install", "playwright"])',
                                   'subprocess.run(["uploader", "--retries=3"])'),
            ".github/workflows/named.yml": src("jobs:", "  deps:", "    steps:",
                                               "      - name: Fetch before npm test",
                                               "        uses: nick-fields/retry@v3",
                                               "        with:",
                                               "          max_attempts: 3",
                                               "          command: npm ci"),
        }, "a network retry of a download")

    def test_an_unclosed_brace_of_zero_modes_is_read_without_a_hang(self):
        # A matcher that backtracks over these repeats never ends, so run()'s hang stop is what ends it.
        self.put("cypress.config.js", "export default { retries: {" + " runMode:0" * 5000 + "\n")
        try:
            proc = run(self.root, "--json")
        except subprocess.TimeoutExpired:
            self.fail("the finder hangs on an unclosed brace of repeated `runMode:0`")
        self.assertIn(proc.returncode, (0, 1), proc.stdout[-2000:] + proc.stderr[-2000:])

    def test_a_latin_1_script_with_no_retry_word_is_read_as_clean(self):
        files = {"web/legacy.js": b"const name = 'Jos\xe9';\n",
                 "tools/legacy.py": b"NAME = 'Jos\xe9'\n",
                 "web/again.js": b"const retries = 'Jos\xe9';\n"}
        for rel, data in files.items():
            self.put(rel, "")
            with open(os.path.join(self.root, rel), "wb") as f:
                f.write(data)
        proc = run(self.root, "--json")
        self.assertEqual([u["path"] for u in json.loads(proc.stdout)["unread"]], ["web/again.js"],
                         "a file with no retry word is listed unread, or one with a retry word is not")

    def test_a_rerun_of_a_failed_ci_job_is_clean(self):
        self.assert_clean({
            ".github/workflows/alarm.yml": src("jobs:", "  again:", "    steps:",
                                               "      - run: gh run rerun ${{ github.event.workflow_run.id }} --failed"),
        }, "a rerun of a failed CI job")

    def test_a_retry_in_product_code_is_clean(self):
        self.assert_clean({
            "src/net.py": src("retries = 3"),
            "src/client.ts": src("export const client = makeClient({ retries: 3 });"),
            "bin/fetch": PY_HEAD + src('SWITCHES = ("-retry-tests-on-failure", "-test-iterations")'),
        }, "a retry in product code")


# ---- hits that are no fixed wait (decision test-practices P5) --------------------------------------
# Each pair is a table of shapes that are no fixed wait and a table of near-by true waits that stay listed.

GONE, KEPT_SLEEP, KEPT_CAP, KEPT_ELAPSED = [], ["sleep"], ["wait-cap"], ["elapsed-assert"]


def rows_of(head, wanted, shapes):
    """A table (see TableCase) from {name: body text}: every row has the same head and wants the same."""
    return {name: (head + body, wanted) for name, body in shapes.items()}


JS_CLOCK_HEAD = 'import { installClock, uninstallClock, sleep } from "./harness.mjs";\n'
JS_TIMER = "await new Promise((r) => setTimeout(r, 500));"


class VirtualClockJsTest(TableCase):
    PATH = "test/%s.test.mjs"

    def test_a_wait_on_the_installed_virtual_clock_is_not_listed(self):
        self.assert_table(self.PATH, {
            **rows_of(JS_CLOCK_HEAD, GONE, {
                "top_level_sleep": src("installClock();", "await sleep(500);", "uninstallClock();"),
                "timer_promise": src("installClock();", JS_TIMER, "uninstallClock();"),
                "inside_a_test": src("installClock();", 'test("a", async () => {', "  await sleep(600);", "});",
                                     "uninstallClock();"),
                "two_spans": src("installClock();", "await sleep(1);", "uninstallClock();",
                                 "installClock();", "await sleep(2);", "uninstallClock();"),
                "helper_for_each_case": src(
                    "beforeEach(() => installClock());", "afterEach(() => uninstallClock());",
                    'test("a", async () => {', "  await sleep(300);", "});"),
                "lone_quote_in_jsx_before_the_clock": src(
                    "const a = <p>Don't</p>;", "installClock();", "await sleep(500);", "uninstallClock();"),
                "slashes_in_a_string_before_the_clock": src(
                    'const u = "http://x/*"; installClock();', "await sleep(500);", "uninstallClock();"),
            }),
            "a_wait_cap_stays_a_wait_cap": (
                JS_CLOCK_HEAD + src("installClock();", "await run({ timeout: 5000 });", "uninstallClock();"), KEPT_CAP),
        })

    def test_a_real_wait_beside_a_virtual_clock_stays_listed(self):
        self.assert_table(self.PATH, rows_of(JS_CLOCK_HEAD, KEPT_SLEEP, {
            "before_the_install": src("await sleep(500);", "installClock();", "uninstallClock();"),
            "after_the_uninstall": src("installClock();", "uninstallClock();", "await sleep(500);"),
            "between_two_spans": src("installClock();", "uninstallClock();", JS_TIMER,
                                     "installClock();", "uninstallClock();"),
            "a_child_sleep_inside_the_span": src("installClock();", 'execSync("sleep 5");', "uninstallClock();"),
        }))

    def test_install_clock_in_a_comment_or_a_string_exempts_nothing(self):
        self.assert_table(self.PATH, rows_of(JS_CLOCK_HEAD, KEPT_SLEEP, {
            "line_comment": src("// installClock();", "await sleep(500);", "// uninstallClock();"),
            "block_comment": src("/* installClock(); */", "await sleep(500);"),
            "string": src('const s = "installClock();";', "await sleep(500);"),
            "multi_line_template": src("const s = `", "installClock();", "`;", "await sleep(500);"),
        }))


VIRTUAL_LOOP = src(
    "import asyncio",
    "import time",
    "",
    "",
    "class VirtualLoop(asyncio.SelectorEventLoop):",
    "    def __init__(self):",
    "        super().__init__()",
    "        self.now = 0.0",
    "",
    "    def time(self):",
    "        return self.now",
    "",
)
RUN_VIRTUAL = src("", "def test_it():", "    loop = VirtualLoop()", "    loop.run_until_complete(scenario())")


class VirtualClockPythonTest(TableCase):
    PATH = "tests/test_%s.py"

    def test_asyncio_sleep_under_the_files_virtual_loop_is_not_listed(self):
        self.put("tests/virtual_loop.py", VIRTUAL_LOOP)
        self.assert_table(self.PATH, rows_of(VIRTUAL_LOOP, GONE, {
            "in_the_scenario": src("async def scenario():", "    await asyncio.sleep(2)") + RUN_VIRTUAL,
            "in_a_stand_in": src("class Sessions:", "    async def __call__(self, up):",
                                 "        await asyncio.sleep(up)", "",
                                 "async def scenario():", "    await Sessions()(60)") + RUN_VIRTUAL,
        }))
        self.assert_table(self.PATH, rows_of("import asyncio\nfrom virtual_loop import VirtualLoop\n", GONE, {
            "a_loop_class_of_another_file": src("", "async def scenario():", "    await asyncio.sleep(2)")
            + RUN_VIRTUAL,
        }))

    def test_a_real_sleep_in_or_near_a_virtual_loop_file_stays_listed(self):
        real_loop = src("import asyncio", "", "class Loop(asyncio.SelectorEventLoop):", "    def turns(self):",
                        "        return 0", "", "async def scenario():", "    await asyncio.sleep(2)", "",
                        "def test_it():", "    Loop().run_until_complete(scenario())")
        in_text = src("import asyncio", "", '"""class VirtualLoop(asyncio.SelectorEventLoop):', "    def time(self):",
                      '        return 0"""', "# loop = VirtualLoop()", "", "async def scenario():",
                      "    await asyncio.sleep(2)")
        virtual = "import unittest\nimport pytest\n" + VIRTUAL_LOOP + src(
            "async def scenario():", "    await asyncio.sleep(2)") + RUN_VIRTUAL
        self.assert_table(self.PATH, {
            "blocking_sleep_beside_the_virtual_loop": (
                VIRTUAL_LOOP + src("def test_it():", "    time.sleep(1)"), KEPT_SLEEP),
            "a_loop_that_keeps_real_time": (real_loop, KEPT_SLEEP),
            "a_virtual_loop_only_in_text": (in_text, KEPT_SLEEP),
            # One sleep runs on the virtual loop. Each row lists only the other one, or the one asyncio.run also runs.
            "an_isolated_asyncio_case_beside": (virtual + src(
                "", "class Case(unittest.IsolatedAsyncioTestCase):", "    async def test_real(self):",
                "        await asyncio.sleep(1)"), KEPT_SLEEP),
            "a_pytest_asyncio_test_beside": (virtual + src(
                "", "@pytest.mark.asyncio", "async def test_real():", "    await asyncio.sleep(1)"), KEPT_SLEEP),
            "asyncio_run_beside": (virtual + src("", "def test_real():", "    asyncio.run(scenario())"), KEPT_SLEEP),
        })


SWIFT_NAP = "try await Task.sleep(nanoseconds: 50_000_000)"
JS_NAP = "await sleep(50);"


def swift_func(*lines):
    return src("func waits() async throws {", *lines, "}")


def js_func(*lines):
    return src("async function waits() {", *lines, "}")


class CappedPollSwiftJsTest(TableCase):
    def test_a_swift_loop_with_a_condition_and_a_cap_is_a_wait_cap(self):
        self.assert_table("tests/%sTests.swift", rows_of("", KEPT_CAP, {
            "while_condition_and_deadline": swift_func("while !ready && Date() < limit {", SWIFT_NAP, "}"),
            "for_range_with_a_break": swift_func("for _ in 0..<50 {", "if ready { break }", SWIFT_NAP, "}"),
            "for_range_with_a_return": swift_func("for _ in 0..<50 {", "if await ok() { return }", SWIFT_NAP, "}"),
            "a_count_after_a_comma_in_the_while_test": swift_func(
                "var waited = 0", "while parked == 0, waited < 3000 {", SWIFT_NAP, "waited += 1", "}"),
            "a_count_after_and_in_the_while_test": swift_func(
                "var polls = 0", "while reads() == before && polls < 200 {", "polls += 1", SWIFT_NAP, "}"),
            "one_line_with_a_count_after_a_binding": swift_func(
                "var tries = 0", "while let pill = app.pill, box.maxY > pill.minY, tries < 20 { Thread.sleep("
                "forTimeInterval: 0.2); tries += 1 }"),
            "a_computed_range_with_a_return": swift_func(
                "for _ in 0..<Int(LoadScale.scaled(seconds) * 100) {", "if parked >= count { return true }",
                SWIFT_NAP, "}"),
            "a_computed_range_with_a_break": swift_func("for _ in 0..<limit {", "if ready { break }", SWIFT_NAP, "}"),
            "a_return_whose_test_holds_a_closure": swift_func(
                "for _ in 0..<500 {", "if urls.contains(where: { held($0) > 0 }) { return true }", SWIFT_NAP, "}"),
            "a_cap_that_reads_the_clock_through_a_helper": src(
                "private func seconds(since start: ContinuousClock.Instant) -> Double {",
                "    let d = ContinuousClock.now - start", "    return Double(d.components.seconds)", "}",
                "func waits(since: String?) -> Double? {", "let start = ContinuousClock.now", "while true {",
                "if stamp() != since { return seconds(since: start) }",
                "if seconds(since: start) > timeout { return nil }", "usleep(2_000)", "}", "}"),
            "an_alarm_task_that_fails_the_case": swift_func(
                'let alarm = Task { try? await Task.sleep(for: .seconds(2)); XCTFail("hung") }',
                "defer { alarm.cancel() }", "while !model.done { await Task.yield() }"),
            "an_alarm_task_that_sets_the_flag_that_ends_the_loop": swift_func(
                "let alarm = Task { try? await Task.sleep(for: .seconds(2)); expired = true }",
                "defer { alarm.cancel() }", "while !model.done && !expired { await Task.yield() }"),
            "an_alarm_task_that_records_an_issue": swift_func(
                'let alarm = Task { try? await Task.sleep(for: .seconds(2)); Issue.record("hung") }',
                "defer { alarm.cancel() }", "while !model.done { await Task.yield() }"),
            "an_alarm_task_that_throws": swift_func(
                "let alarm = Task { try await Task.sleep(for: .seconds(2)); throw Hung() }",
                "defer { alarm.cancel() }", "while !model.done { await Task.yield() }"),
            "an_alarm_task_that_resumes_the_continuation_with_an_error": swift_func(
                "let alarm = Task { try? await Task.sleep(for: .seconds(2)); waiter.resume(throwing: Hung()) }",
                "defer { alarm.cancel() }", "while !model.done { await Task.yield() }"),
        }))

    def test_a_js_loop_with_a_condition_and_a_cap_is_a_wait_cap(self):
        self.assert_table("tests/%s.test.js", rows_of("", KEPT_CAP, {
            "deadline_with_a_return": js_func("while (Date.now() < end) {", "if (await ok()) return;", JS_NAP, "}"),
            "condition_and_deadline": js_func("while (!ready && Date.now() < end) {", JS_TIMER, "}"),
            "counted_for_with_a_break": js_func("for (let i = 0; i < 50; i++) {", "if (ready) break;", JS_NAP, "}"),
            "for_ever_that_returns_and_throws_at_its_deadline": js_func(
                "const deadline = Date.now() + 5000;", "for (;;) {", "const v = await check();", "if (v) return v;",
                'if (Date.now() > deadline) throw new Error("timed out");', JS_NAP, "}"),
            "while_true_that_returns_and_throws_at_its_deadline": js_func(
                "const deadline = Date.now() + 5000;", "while (true) {", "if (await ok()) return;",
                'if (Date.now() > deadline) throw new Error("timed out");', JS_NAP, "}"),
        }))

    def test_a_swift_loop_with_only_one_of_the_two_stays_a_sleep(self):
        self.assert_table("tests/%sTests.swift", rows_of("", KEPT_SLEEP, {
            "condition_and_no_cap": swift_func("while !ready {", SWIFT_NAP, "}"),
            "cap_and_no_condition": swift_func("for _ in 0..<50 {", SWIFT_NAP, "}"),
            "deadline_and_no_condition": swift_func("while Date() < limit {", SWIFT_NAP, "}"),
            "sleep_after_the_loop": swift_func("for _ in 0..<50 {", "if ready { break }", "}", SWIFT_NAP),
            "nested_the_outer_has_the_cap": swift_func("for _ in 0..<50 {", "while !ready {", SWIFT_NAP, "}", "}"),
            "a_break_that_leaves_a_switch": swift_func(
                "for _ in 0..<50 {", "switch state {", "case .done: break", "default: poke()", "}", SWIFT_NAP, "}"),
            "a_count_and_no_condition_in_the_while_test": swift_func(
                "var polls = 0", "while polls < 200 {", "polls += 1", SWIFT_NAP, "}"),
            "a_condition_and_no_count_after_a_comma": swift_func("while parked == 0, ready {", SWIFT_NAP, "}"),
            "a_computed_range_and_no_exit": swift_func("for _ in 0..<limit {", SWIFT_NAP, "}"),
            "a_return_only_inside_a_closure": swift_func(
                "for _ in 0..<500 {", "urls.forEach { if held($0) { return } }", SWIFT_NAP, "}"),
            "a_helper_cap_and_no_condition": src(
                "private func seconds(since start: ContinuousClock.Instant) -> Double {",
                "    let d = ContinuousClock.now - start", "    return Double(d.components.seconds)", "}",
                "func waits() {", "let start = ContinuousClock.now", "while true {",
                "if seconds(since: start) > timeout { return }", "usleep(2_000)", "}", "}"),
            "a_task_sleep_that_nothing_cancels": swift_func(
                "let deadline = ContinuousClock.now + timeout",
                "let alarm = Task { if (try? await Task.sleep(until: deadline)) != nil { self.changed() } }",
                "while count(what) < n { await nextChange() }"),
            "the_exit_only_in_a_comment": swift_func(
                "for _ in 0..<50 {", "// if ready { break }", SWIFT_NAP, "}"),
            "a_delayed_stimulus_that_finishes_the_awaited_work": swift_func(
                "let poke = Task { try? await Task.sleep(for: .seconds(2)); model.finish() }",
                "defer { poke.cancel() }", "while !model.done { await Task.yield() }"),
            "a_delayed_release_of_the_gate_the_loop_waits_on": swift_func(
                "let release = Task.detached { try? await Task.sleep(for: .milliseconds(200)); gate.open() }",
                "defer { release.cancel() }", "while gate.isClosed { await Task.yield() }"),
            "a_delayed_stimulus_that_asserts_before_it_fires": swift_func(
                "let tap = Task {", "try? await Task.sleep(for: .seconds(1))", "XCTAssertTrue(store.items.isEmpty)",
                "store.publish(item)", "}", "defer { tap.cancel() }",
                "while store.items.isEmpty { await Task.yield() }"),
            "a_failure_inside_a_guard_with_work_after_it": swift_func(
                "let poke = Task {", "try? await Task.sleep(for: .seconds(2))",
                "guard ok else { XCTFail(); return }", "publish()", "}",
                "defer { poke.cancel() }", "while !model.done { await Task.yield() }"),
            "a_failure_and_then_work": swift_func(
                'let alarm = Task { try? await Task.sleep(for: .seconds(2)); XCTFail("hung"); model.finish() }',
                "defer { alarm.cancel() }", "while !model.done { await Task.yield() }"),
            "an_alarm_task_that_only_wakes_the_loop": swift_func(
                "let deadline = ContinuousClock.now + timeout",
                "let alarm = Task { if (try? await Task.sleep(until: deadline)) != nil { self.changed() } }",
                "defer { alarm.cancel() }",
                "while count(what) < n, ContinuousClock.now < deadline { await nextChange() }"),
        }))

    def test_a_js_loop_with_only_one_of_the_two_stays_a_sleep(self):
        self.assert_table("tests/%s.test.js", rows_of("", KEPT_SLEEP, {
            "condition_and_no_cap": js_func("while (!ready) {", JS_NAP, "}"),
            "cap_and_no_condition": js_func("for (let i = 0; i < 50; i++) {", JS_NAP, "}"),
            "deadline_and_no_condition": js_func("while (Date.now() < end) {", JS_NAP, "}"),
            "sleep_after_the_loop": js_func("for (let i = 0; i < 50; i++) {", "if (ready) break;", "}", JS_NAP),
            "nested_the_outer_has_the_cap": js_func(
                "for (let i = 0; i < 50; i++) {", "while (!ready) {", JS_NAP, "}", "}"),
            "a_break_that_leaves_a_switch": js_func(
                "for (let i = 0; i < 50; i++) {", 'switch (state) { case "done": break; default: poke(); }',
                JS_NAP, "}"),
            "for_ever_that_throws_at_a_deadline_and_waits_for_nothing": js_func(
                "for (;;) {", 'if (Date.now() > deadline) throw new Error("done");', JS_NAP, "}"),
            "for_ever_that_returns_and_has_no_deadline": js_func("for (;;) {", "if (ready) return;", JS_NAP, "}"),
            "while_true_that_only_checks_an_error_flag": js_func(
                "while (true) {", "if (failed) return;",
                'if (Date.now() > deadline) throw new Error("done");', JS_NAP, "}"),
            "the_exit_only_in_text": js_func(
                "for (let i = 0; i < 50; i++) {", "// if (ready) break;", 'log("if (ready) return; //");',
                "log(`", "if (ready) break;", "`);", JS_NAP, "}"),
        }))


class OwnBoundTest(FinderCase):
    """Which lines carry `own_bound`. A table maps a row name to (source, needles of the lines that carry it). A row
    with no needle holds a shared bound or no bound of its own."""

    maxDiff = None

    def assert_own(self, *tables):
        """Each table is (path pattern, rows). One run answers every table, so one diff names every wrong row."""
        rows = [(path % name, text, needles) for path, table in tables for name, (text, needles) in table.items()]
        for rel, text, _ in rows:
            self.put(rel, text)
        _, out = self.report()
        self.assertEqual(out["unread"], [], "a fixture is not read")
        got = {rel: sorted(f["line"] for f in out["findings"] if f["path"] == rel and f.get("own_bound"))
               for rel, _, _ in rows}
        self.assertEqual(got, {rel: sorted(lineno(text, n) for n in needles) for rel, text, needles in rows})

    def test_a_swift_loop_head_that_holds_its_own_clock_bound(self):
        since = "Date().timeIntervalSince(started)"
        self.assert_own(
            ("tests/%sTests.swift", {
                "while_with_a_sleep": (swift_func(
                    "let started = Date()", "while !done && %s < 60 {" % since, SWIFT_NAP, "}"), ["while !done"]),
                "while_with_a_yield": (swift_func(
                    "let deadline = Date().addingTimeInterval(60)", "while !done && Date() < deadline {",
                    "await Task.yield()", "}"), ["while !done"]),
                "while_with_the_clock_alone": (swift_func(
                    "let started = ProcessInfo.processInfo.systemUptime",
                    "while ProcessInfo.processInfo.systemUptime - started < 5 {", "step()", "}"), ["while Process"]),
                "a_shared_bound": (swift_func(
                    "let started = Date()", "while !done && %s < UIWait.hang {" % since, SWIFT_NAP, "}"), []),
                "a_loop_on_progress": (swift_func("while !done && seen.count < 64 {", "step()", "}"), []),
                "a_loop_only_in_text": (swift_func(
                    'let note = "open /* and // and # in a string"', 'let doc = """',
                    "while %s < 61 { step() }" % since, '"""', "// while %s < 62 { step() }" % since,
                    "/* while %s < 63 { step() } */" % since, 'let lone = "don\'t"'), []),
            }))

    def test_a_js_loop_head_that_holds_its_own_clock_bound(self):
        self.assert_own(
            ("tests/%s.test.js", {
                "while_with_a_sleep": (js_func(
                    "const start = Date.now();", "while (!done && Date.now() - start < 60000) {", JS_NAP, "}"),
                    ["while (!done"]),
                "for_with_no_sleep": (js_func(
                    "const deadline = Date.now() + 60000;", "for (; !done && Date.now() < deadline;) {",
                    "await tick();", "}"), ["for (;"]),
                "a_shared_bound": (js_func(
                    "const start = Date.now();", "while (!done && Date.now() - start < HANG) {", JS_NAP, "}"), []),
                "a_loop_on_progress": (js_func("while (!done && seen.length < 64) {", "step();", "}"), []),
                "a_loop_only_in_text": (js_func(
                    'const note = "open /* and // and # in a string";', "const doc = `",
                    "while (Date.now() - start < 61000) {}", "`;", "// while (Date.now() - start < 62000) {}",
                    "/* while (Date.now() - start < 63000) {} */", "const el = <p>Don't</p>;"), []),
            }))

    def test_a_python_loop_head_that_holds_its_own_clock_bound(self):
        def py(*lines):
            return src("import time", "from shared import HANG", "BOUND = 60", "def test_it():", *lines)

        def waiter(params, *before):
            name = params.split("=")[0]
            return py("    pass", "def wait_for(%s):" % params, *before, "    end = time.monotonic() + %s" % name,
                      "    while time.monotonic() < end:", "        step()")

        def method(bound):
            return src("import time", "from shared import HANG", "class D:", "    OTHER = 30", "class C:",
                       "    LIMIT = 30", "    SHARED = HANG", "    def waits(self):",
                       "        end = time.monotonic() + %s" % bound, "        while time.monotonic() < end:",
                       "            step()")

        self.assert_own(
            ("tests/test_%s.py", {
                "a_deadline": (py("    deadline = time.monotonic() + BOUND", "    while time.monotonic() < deadline:",
                                  "        step()"), ["while time"]),
                "elapsed_time": (py("    start = time.monotonic()",
                                    "    while not done() and time.monotonic() - start < 60:",
                                    "        time.sleep(0.1)"), ["while not"]),
                "a_shared_bound": (py("    deadline = time.monotonic() + HANG", "    while time.monotonic() < deadline:",
                                      "        step()"), []),
                "a_parameter_default": (waiter("timeout=5.0"), ["while time"]),
                "a_keyword_only_default": (src(
                    "import time", "def wait_for(*, timeout=30):", "    start = time.monotonic()",
                    "    while time.monotonic() - start < timeout:", "        step()"), ["while time"]),
                "a_default_of_none": (waiter("timeout=None"), []),
                "a_shared_default": (waiter("timeout=HANG"), []),
                "a_default_that_names_a_module_number": (waiter("timeout=BOUND"), ["while time"]),
                "a_keyword_only_default_that_names_a_module_number": (src(
                    "import time", "WAIT = 10", "def wait_for(*, timeout=WAIT):",
                    "    end = time.monotonic() + timeout", "    while time.monotonic() < end:", "        step()"),
                    ["while time"]),
                "a_default_that_names_a_later_reassigned_name": (waiter("timeout=BOUND") + src("BOUND = load()"), []),
                "a_default_that_is_reassigned": (waiter("timeout=5.0", "    timeout = load()"), []),
                "a_parameter_with_no_default": (waiter("BOUND"), []),
                "a_class_constant_through_self": (method("self.LIMIT"), ["while time"]),
                "a_class_constant_through_the_class": (method("C.LIMIT"), ["while time"]),
                "a_class_constant_that_is_shared": (method("self.SHARED"), []),
                "a_constant_of_another_class": (method("self.OTHER"), []),
            }))

    def test_an_own_number_on_the_other_side_of_the_clock(self):
        def closing(start, test):
            return swift_func(start, "repeat { step() } while !done && %s" % test)

        now = "let started = Date()"
        continuous = "let started = ContinuousClock.now"
        dispatch = "let started = DispatchTime.now()"
        self.assert_own(
            ("tests/%sTests.swift", {
                name: (closing(start, test), ["repeat"] if own else []) for name, start, test, own in (
                    ("start_plus_a_number", now, "Date() < started + 60", True),
                    ("adding_time_interval", now, "Date() < started.addingTimeInterval(60)", True),
                    ("continuous_clock", continuous, "ContinuousClock.now < started + .seconds(60)", True),
                    ("dispatch_time", dispatch, "DispatchTime.now() < started + .seconds(60)", True),
                    ("since_now", "let deadline = Date(timeIntervalSinceNow: 60)", "Date() < deadline", True),
                    ("a_time_interval", now, "Date().timeIntervalSince(started) < TimeInterval(60)", True),
                    ("start_plus_the_shared_bound", now, "Date() < started + UIWait.hang", False),
                )
            }),
            ("tests/%s.test.js", {
                "start_plus_a_number": (js_func(
                    "const start = Date.now();", "do { step(); } while (!done && Date.now() < start + 60000);"),
                    ["do {"]),
                "start_plus_a_shared_name": (js_func(
                    "const start = Date.now();", "do { step(); } while (!done && Date.now() < start + HANG);"), []),
            }))

    def test_an_offset_beside_a_shared_bound_is_not_an_own_number(self):
        self.assert_own(
            ("tests/%sTests.swift", {
                "offset": (swift_func(
                    "let started = Date()",
                    "repeat { step() } while !done && Date().timeIntervalSince(started) + 1 < UIWait.hang"), []),
            }),
            ("tests/%s.test.js", {
                "offset": (js_func(
                    "const start = Date.now();", "do { step(); } while (!done && Date.now() - start + 1 < HANG);"), []),
            }))

    def test_a_parameter_or_a_reassigned_default_is_not_the_outer_number(self):
        self.assert_own(
            ("tests/%s.test.js", {
                "a_parameter_shadows_the_constant": (src(
                    "const T = 5000;", "function w(T) { return waitFor(ready, { timeout: T }); }",
                    "await waitFor(other, { timeout: T });"), ["waitFor(other"]),
            }),
            ("tests/test_%s.py", {
                "a_default_that_is_reassigned": (src(
                    "from shared import load", "def f(p, timeout=5):", "    timeout = load()",
                    "    p.wait(timeout=timeout)", "def g(p, limit=30):", "    p.join(timeout=limit)"), ["p.join"]),
            }))

    def test_an_own_number_under_a_class_name_a_shorthand_or_a_default(self):
        self.assert_own(
            ("tests/test_%s.py", {
                "a_class_constant": (src(
                    "from shared import HANG", "class C:", "    LIMIT = 30", "    SHARED = HANG",
                    "    def m(self, p):", "        p.wait(timeout=self.LIMIT)", "        p.join(timeout=C.LIMIT)",
                    "        p.poll(timeout=self.SHARED)"), ["p.wait", "p.join"]),
                "a_default_that_names_a_module_number": (src(
                    "from shared import HANG", "WAIT = 10", "MOVED = 20", "MOVED = load()",
                    "def f(p, timeout=WAIT):", "    p.wait(timeout=timeout)",
                    "def g(p, limit=HANG):", "    p.join(timeout=limit)",
                    "def h(p, cap=MOVED):", "    p.poll(timeout=cap)"), ["p.wait"]),
            }),
            ("tests/%sTests.swift", {
                "a_type_constant": (src(
                    "struct S {", "    static let limit = 60.0", "    func waits() {", "        let started = Date()",
                    "        repeat { step() } while !done && Date().timeIntervalSince(started) < S.limit",
                    "    }", "}"), ["repeat"]),
            }),
            ("tests/%s.test.js", {
                "a_shorthand": (src("const timeout = 3000;", "await waitFor(ready, { timeout });"), ["waitFor"]),
                "a_shared_shorthand": (src(
                    'import { timeout } from "./shared";', "await waitFor(ready, { timeout });"), []),
                "a_parameter_default": (src(
                    "function w(limit = 60000) { return waitFor(ready, { timeout: limit }); }"), ["function w"]),
                "a_braceless_do": (js_func(
                    "const deadline = Date.now() + 60_000;", "do step(); while (!done && Date.now() < deadline);"),
                    ["do step"]),
            }))

    def assert_warned(self, rows):
        """Each row maps a name to (Swift source, wanted categories, needles of the own_bound lines). Every row is
        its own file. `--check` passes: a row here warns and refuses no merge, so it lists no elapsed-assert or sleep."""
        for name, (text, _, _) in rows.items():
            self.put("tests/%sTests.swift" % name, text)
        code, out = self.report("--check")
        got = {name: sorted((f["category"], f["line"], bool(f.get("own_bound"))) for f in out["findings"]
                            if f["path"] == "tests/%sTests.swift" % name) for name in rows}
        self.assertEqual(got, {name: sorted((cat, lineno(text, n), True) for cat, n in zip(cats, needles))
                               for name, (text, cats, needles) in rows.items()})
        self.assertEqual(code, 0, "a warning fails --check (exit %d)" % code)

    def test_a_swift_timer_that_fails_a_waiter_holds_its_own_bound(self):
        def timer(delay, does="once.fire(false)"):
            return "DispatchQueue.global().asyncAfter(deadline: .now() + %s) { %s }" % (delay, does)

        def one(*lines, delay="5"):
            return (swift_func(*lines), ["wait-cap"], ["asyncAfter(deadline: .now() + %s)" % delay])

        self.assert_warned({
            "fires_false": one("waiters.append(once)", timer("5")),
            "in_a_continuation": one(
                "await withCheckedContinuation { (cont: CheckedContinuation<Bool, Never>) in",
                "let once = Once(cont)", timer("5"), "}"),
            "a_seconds_interval": one("let resumed = await answered { finish in", timer(".seconds(5)", "finish(false)"), "}",
                delay=".seconds(5)"),
            "after_comment_openers_in_text": one(
                'let note = "open /* and // and # in a string"', 'let doc = """', "/*", '"""',
                'let lone = "don\'t"', timer("5")),
            "a_timer_only_in_text": (swift_func(
                'let note = "%s"' % timer("5"), 'let doc = """', timer("6"), '"""', "// " + timer("7"),
                "/* " + timer("8") + " */", 'let lone = "don\'t"'), [], []),
            "a_delay_that_delivers_after_a_parameter": (swift_func(
                timer("delay", "self.deliver(proto)")), [], []),
        })

    def test_a_swift_timer_on_a_shared_or_passed_delay_has_no_own_bound(self):
        def timer(delay):
            return swift_func("DispatchQueue.global().asyncAfter(deadline: .now() + %s) { once.fire(false) }" % delay)

        self.assert_own(("tests/%sTests.swift", {
            "a_shared_bound": (timer("UIWait.hang"), []),
            "a_delay_named_elsewhere": (timer("Limits.reply"), []),
        }))

    def test_a_swift_clock_read_through_min_or_a_helper_warns_on_the_assert(self):
        helpers = src(
            "private func ms(_ d: Duration) -> Double { Double(d.components.seconds) * 1000 }",
            "private func fastest(_ runs: Int = 12, _ body: () -> Void) -> Double {",
            "    (0..<runs).map { _ in",
            "        let start = ContinuousClock.now",
            "        body()",
            "        return ms(ContinuousClock.now - start)",
            "    }.min()!",
            "}",
        )

        def timed(*lines):
            return helpers + swift_func(*lines)

        def warned(text, *needles):
            return (text, ["wait-cap"] * len(needles), list(needles))

        start = "let start = ContinuousClock.now"
        self.assert_warned({
            "a_scalar_min": warned(timed(
                "var best = Double.infinity", "for _ in 0..<12 {", start, "work()",
                "best = min(best, ms(ContinuousClock.now - start))", "}",
                'XCTAssertLessThan(best, Budget.cold, "a cold read took \\(best) ms")'), "XCTAssertLessThan(best"),
            "an_array_min": warned(timed(
                "var best = [Double.infinity, Double.infinity]", "for n in 0..<2 {", start, "work()",
                "best[n] = min(best[n], ms(ContinuousClock.now - start))", "}",
                "for n in 0..<2 {", "XCTAssertLessThan(best[n], bound)", "}"), "XCTAssertLessThan(best[n]"),
            "a_min_with_no_wrapper": warned(swift_func(
                "var best = Duration.seconds(9)", start, "work()", "best = min(best, ContinuousClock.now - start)",
                "#expect(best < budget)"), "#expect(best"),
            "a_helper_with_a_trailing_closure": warned(timed(
                "let took = fastest { work() }", "XCTAssertLessThan(took, budget)",
                "let again = fastest { more() }", "XCTAssertLessThan(again, Budget.body)"),
                "XCTAssertLessThan(took", "XCTAssertLessThan(again"),
            "after_comment_openers_in_text": warned(timed(
                'let note = "open /* and // and # in a string"', 'let doc = """', "/*", '"""',
                'let lone = "don\'t"', "let took = fastest { work() }", "XCTAssertLessThan(took, budget)"),
                "XCTAssertLessThan(took"),
            "the_reads_only_in_text": warned(timed(
                "var best = 9.0", 'let note = "best = min(best, ms(ContinuousClock.now - start))"',
                'let doc = """', "let best = fastest { work() }", '"""', "// best = fastest { work() }",
                "/* best = min(best, ms(ContinuousClock.now - start)) */", "XCTAssertLessThan(best, budget)")),
            "a_min_of_no_clock": warned(swift_func(
                "var best = 9.0", "best = min(best, cost(of: rows))", "XCTAssertLessThan(best, budget)")),
            "a_min_of_a_call_handed_a_clock": warned(swift_func(
                "var best = 9.0", "best = min(best, store.cost(at: Date()))", "XCTAssertLessThan(best, budget)")),
            "a_helper_that_reads_no_clock": warned(src(
                "private func fewest(_ body: () -> Int) -> Int {", "    (0..<3).map { _ in body() }.min()!", "}")
                + swift_func("let took = fewest { rows.count }", "XCTAssertLessThan(took, budget)")),
            "a_floor_on_the_helper": warned(timed(
                "let took = fastest { work() }", "XCTAssertGreaterThanOrEqual(took, floor)")),
            "the_same_name_in_another_function": warned(
                timed("var best = 9.0", start, "best = min(best, ms(ContinuousClock.now - start))", "log(best)")
                + swift_func("let best = rows.count", "XCTAssertLessThan(best, budget)")),
        })

    def test_a_swift_clock_difference_that_needs_no_min_stays_an_elapsed_assert(self):
        text = swift_func("let start = ContinuousClock.now", "let took = ms(min(ContinuousClock.now - start, cap))",
                          "let spent = ContinuousClock.now - start", "XCTAssertLessThan(spent, budget)")
        self.put("tests/StillTests.swift", text)
        code, out = self.report("--check")
        self.assertEqual(self.rows(out), pinned("tests/StillTests.swift", text,
                                                ("XCTAssertLessThan(spent", "elapsed-assert")))
        self.assertEqual(code, 1, "a plain elapsed-assert no longer fails --check")

    def test_a_playwright_config_limit_is_not_an_own_wait_cap(self):
        config = src(
            "import { defineConfig } from '@playwright/test';",
            "export default defineConfig({",
            "  timeout: 60_000,",
            "  expect: { timeout: 10_000 },",
            "  webServer: {",
            "    command: 'serve',",
            "    timeout: 240_000,",
            "  },",
            "});",
        )
        self.assert_own(
            ("tests/%s/offline.config.ts", {"offline": (config, [])}),
            ("tests/%s/served.config.ts", {"served": (config, [])}),
            ("tests/%s.spec.ts", {
                "an_assertion_limit_in_a_spec": (src("await expect(row).toBeVisible({ timeout: 10_000 });"), ["expect"]),
            }))


def listened(*timer):
    """A promise that a close event resolves, with the timer lines beside its listener."""
    return src("await new Promise((resolve, reject) => {", '  sock.on("close", resolve);', *["  " + t for t in timer], "});")


class RacedCapTest(TableCase):
    PATH = "test/%s.test.mjs"

    def test_a_timer_raced_against_the_work_is_a_wait_cap(self):
        self.assert_table(self.PATH, rows_of("", KEPT_CAP, {
            "resolving_timer": src("await Promise.race([work, new Promise((r) => setTimeout(r, 5000))]);"),
            "rejecting_timer_on_its_own_line": src(
                "await Promise.race([", "  work(),",
                '  new Promise((_, no) => setTimeout(() => no(new Error("hung")), 5000)),', "]);"),
            "a_cap_cleared_when_the_wanted_output_arrives": src(
                "await new Promise((resolve, reject) => {",
                '  const t = setTimeout(() => reject(new Error("never ready")), 5000);',
                '  out.on("data", (d) => { if (d.includes("ready")) { clearTimeout(t); resolve(); } });', "});"),
            "a_cap_beside_a_listening_listener_and_an_error_listener": src(
                "await new Promise((res, rej) => {", '  server.on("error", rej);', '  server.on("listening", res);',
                '  setTimeout(() => rej(new Error("not listening")), 2000);', "});"),
            "a_cap_cleared_when_the_socket_opens": src(
                "await new Promise((resolve, reject) => {",
                '  const t = setTimeout(() => reject(new Error("closed")), 500);',
                '  ws.addEventListener("open", () => { clearTimeout(t); resolve(); });', "});"),
            "a_cap_beside_the_first_line_of_a_child": src(
                "await new Promise((resolve, reject) => {", '  child.stdout.once("data", () => resolve());',
                '  child.on("error", reject);', '  setTimeout(() => reject(new Error("silent")), 10000);', "});"),
            "a_cap_that_throws": listened('setTimeout(() => { throw new Error("hung"); }, 100);'),
            "a_cap_that_asserts_a_failure": listened('setTimeout(() => assert.fail("hung"), 100);'),
            "a_cap_that_calls_a_bare_fail": listened('setTimeout(() => fail("hung"), 100);'),
            "a_cap_that_exits_the_run_red": listened("setTimeout(() => process.exit(1), 100);"),
            "a_cap_that_clears_its_listener_and_rejects": listened(
                "const t = setTimeout(() => {", "  clearTimeout(t);", '  sock.removeListener("close", resolve);',
                '  reject(new Error("hung"));', "}, 100);"),
            "a_reject_beside_work_named_only_in_text": listened(
                "setTimeout(() => {", "  // sock.end()", "  /* child.kill(9) */",
                '  reject(new Error("// sock.destroy() /* don\'t"));', "}, 100);"),
        }))

    def test_a_timer_that_races_no_work_stays_a_sleep(self):
        self.assert_table(self.PATH, {**rows_of("", KEPT_SLEEP, {
            "after_the_race": src("await Promise.race([work, other]);", JS_TIMER),
            "promise_all": src("await Promise.all([work, new Promise((r) => setTimeout(r, 500))]);"),
            "no_work_arm": src("await Promise.race([new Promise((r) => setTimeout(r, 500))]);"),
            "a_listener_that_does_not_settle_the_promise": src(
                "await new Promise((resolve) => {", "  sw.addEventListener('message', () => seen++);",
                "  setTimeout(resolve, 500);", "});"),
            "a_timer_cleared_at_once_and_not_on_an_event": src(
                "await new Promise((resolve) => {", "  const t = setTimeout(resolve, 500);", "  clearTimeout(t2);",
                '  child.on("close", () => {});', "});"),
            "a_sleep_inside_the_work_arm": src(
                "await Promise.race([(async () => {", "  await sleep(500);", "  await go();", "})(), done]);"),
            "a_delay_beside_an_error_listener": src(
                "await new Promise((res, rej) => {", '  server.on("error", rej);', "  setTimeout(res, 2000);", "});"),
            "a_delay_that_an_abort_rejects": src(
                "await new Promise((resolve, reject) => {", "  const t = setTimeout(resolve, 500);",
                '  signal.addEventListener("abort", () => { clearTimeout(t); reject(signal.reason); });', "});"),
            "a_settle_delay_after_the_first_line_of_a_child": src(
                "await new Promise((resolve, reject) => {",
                '  child.stdout.once("data", () => setTimeout(resolve, 1000));', '  child.on("error", reject);', "});"),
            "race_named_only_in_text": src('log("await Promise.race([work, //");', JS_TIMER, 'log("]);");'),
            "a_timer_beside_a_listener_that_resolves_another_value": src(
                "await new Promise((resolve) => {",
                "  sw.addEventListener('controllerchange', () => resolve(true), { once: true });",
                "  setTimeout(() => resolve(false), 15_000);", "});"),
            "a_grace_delay_beside_the_exit_of_a_child": src(
                "await new Promise((resolve) => {", '  child.on("exit", (c) => resolve(c));',
                '  setTimeout(() => resolve("alive"), 500);', "});"),
            "a_kill_timer_cleared_on_close": src(
                "await new Promise((resolve) => {", '  const guard = setTimeout(() => child.kill("SIGKILL"), 20000);',
                '  child.on("close", () => {', "    clearTimeout(guard);", "    resolve();", "  });", "});"),
            "a_send_whose_error_alone_rejects": listened('setTimeout(() => ws.send("p").catch(reject), 200);'),
            "a_destroy_with_an_error": listened('setTimeout(() => sock.destroy(new Error("x")), 100);'),
            "a_fail_method_of_another_object": listened("setTimeout(() => fake.fail(), 100);"),
            "a_reject_and_then_a_close": listened(
                'setTimeout(() => { reject(new Error("hung")); sock.close(); }, 100);'),
            "a_run_that_exits_green": listened("setTimeout(() => process.exit(0), 100);"),
            "a_kill_only_in_a_comment": listened("setTimeout(() => { sock.end() /* child.kill(9) */ }, 100);"),
            "a_reject_only_in_text": listened(
                "setTimeout(() => {", '  log("// reject(new Error()) don\'t");', "  log(`", "reject();",
                "`);", "}, 100);"),
        }), **rows_of("", ["sleep", "sleep"], {  # both timers of the window are fixed waits
            "a_quiet_window_that_each_chunk_restarts": src(
                "await new Promise((resolve) => {", "  let t = setTimeout(resolve, 200);",
                '  out.on("data", () => { clearTimeout(t); t = setTimeout(resolve, 200); });', "});"),
            "a_quiet_window_that_resolves_what_it_read": src(
                "await new Promise((resolve) => {", "  let t = setTimeout(() => resolve(lines), 200);",
                '  out.on("data", () => { clearTimeout(t); t = setTimeout(() => resolve(lines), 200); });',
                '  out.on("end", resolve);', "});"),
        })})

    def test_a_swift_task_group_cap_stays_a_sleep(self):
        self.assert_table("tests/%sTests.swift", rows_of("", KEPT_SLEEP, {
            "task_group": swift_func(
                "try await withThrowingTaskGroup(of: Void.self) { group in", "group.addTask { try await work() }",
                "group.addTask { try await Task.sleep(nanoseconds: 5_000_000_000) }", "try await group.next()", "}"),
        }))


AGES = src(
    "import os",
    "import time",
    "from datetime import datetime, timedelta",
    "",
    "def days_ago(n):",
    "    return (datetime.now().date() - timedelta(days=n)).isoformat()",
    "",
    "def age(path):",
    "    when = int(time.time()) - 7200",
    "    os.utime(path, (when, when))",
    "    return when",
    "",
    "def aged(path, seconds):",
    "    when = int(time.time()) - seconds",
    "    os.utime(path, (when, when))",
    "    return when",
    "",
    "def since(start):",
    "    return time.time() - start",
    "",
    "def run_it():",
    "    started = time.time()",
    '    return 0, "ok", time.time() - started',
    "",
)


def py_test(*lines):
    return src("def test_it(self):", *["    " + line for line in lines])


class ExactEqualityTest(TableCase):
    PATH = "tests/test_%s.py"

    def test_an_exact_equality_on_a_date_an_mtime_or_a_fixed_tuple_is_a_value_check(self):
        self.assert_table(self.PATH, rows_of(AGES, GONE, {
            "date": py_test("self.assertEqual(first_seen(row), days_ago(3))"),
            "date_in_a_tuple": py_test("self.assertEqual((counts(row), first_seen(row)), ((1, 0, 0), days_ago(2)))"),
            "date_in_a_list": py_test("self.assertEqual([first_seen(row)], [days_ago(5)])"),
            "mtime": py_test("when = age(path)", 'self.assertEqual(int(os.stat(path).st_mtime), when, "not aged")'),
            "mtime_plain_assert": py_test("when = age(path)", "assert os.path.getmtime(path) == when"),
            "fixed_tuple": py_test("rc, text, secs = run_it()", 'self.assertEqual((rc, text), (0, "ok"), "runs")'),
            "fixed_tuple_plain_assert": py_test("rc, text, secs = run_it()", 'assert (rc, text) == (0, "ok")'),
            "a_stamp_aged_by_a_parameter": py_test(
                "when = aged(path, 7200)", 'self.assertEqual(int(os.stat(path).st_mtime), when, "not aged")'),
            "an_upper_case_constant_off_a_clock": py_test(
                "AGE = 7200", "when = age(path)", "self.assertEqual(int(time.time() - AGE), when)"),
        }))

    def test_an_exact_equality_on_elapsed_time_stays_listed(self):
        self.assert_table(self.PATH, rows_of(AGES, KEPT_ELAPSED, {
            "difference_in_place": py_test("t0 = time.monotonic()", "self.assertEqual(int(time.monotonic() - t0), 2)"),
            "difference_plain_assert": py_test("t0 = time.monotonic()", "assert round(time.monotonic() - t0) == 1"),
            "difference_through_a_name": py_test(
                "t0 = time.monotonic()", "took = time.monotonic() - t0", "self.assertEqual(int(took), 1)"),
            "difference_of_two_names": py_test(
                "start = time.time()", "end = time.time()", "assert end - start == 0"),
            "a_bound_on_an_mtime": py_test("self.assertLess(time.time() - os.stat(path).st_mtime, 60)"),
            "difference_from_an_upper_case_start": py_test(
                "T0 = time.time()", "assert int(time.time() - T0) == 0"),
            "subscript_of_a_returned_tuple": py_test("r = run_it()", "self.assertEqual(int(r[2]), 0)"),
            "a_parameter_that_is_handed_a_clock_reading": py_test(
                "t0 = time.monotonic()", "self.assertEqual(int(since(t0)), 0)"),
        }))


def swift_test(*lines):
    return src("func testIt() {", *lines, "}")


class FixedDatesSwiftTest(TableCase):
    PATH = "tests/%sTests.swift"
    FIXED = src("let stamp = Date(timeIntervalSince1970: 1_791_666_041)",
                "let base = Date(timeIntervalSince1970: 1_760_000_000)")

    def test_the_interval_between_two_fixed_dates_is_not_elapsed_time(self):
        self.assert_table(self.PATH, rows_of(self.FIXED, GONE, {
            "under_a_tolerance": swift_test("#expect(abs(at.timeIntervalSince(stamp) - 0.617) < 0.001)"),
            "range_bounds": swift_test("#expect(r.upperBound.timeIntervalSince(r.lowerBound) == 240)"),
            "xctest": swift_test("XCTAssertEqual(stamp.timeIntervalSince(base), 31_666_041)"),
        }))

    def test_an_interval_with_a_clock_on_one_side_stays_listed(self):
        self.assert_table(self.PATH, rows_of(self.FIXED, KEPT_ELAPSED, {
            "clock_receiver": swift_test("#expect(Date().timeIntervalSince(stamp) < 5)"),
            "clock_argument": swift_test("XCTAssertLessThan(stamp.timeIntervalSince(Date()), 5)"),
            "dot_now": swift_test("#expect(deadline.timeIntervalSince(.now) < 5)"),
            "name_that_holds_date": swift_test("let begun = Date()", "#expect(done.timeIntervalSince(begun) < 5)"),
            "name_that_holds_date_now": swift_test("let end = Date.now", "#expect(end.timeIntervalSince(stamp) < 5)"),
        }))


PY_TOOK = src("import time", "")
SWIFT_SINCE = "Date().timeIntervalSince(start)"
JS_SINCE = "Date.now() - t0"


def py_took(*asserts):
    return py_test("t0 = time.monotonic()", "took = time.monotonic() - t0", *asserts)


def js_took(*asserts):
    return src("const t0 = Date.now();", *asserts)


def swift_took(*asserts):
    return swift_test("let start = Date()", *asserts)


class FloorTest(TableCase):
    def test_a_python_floor_on_elapsed_time_is_not_listed(self):
        self.assert_table("tests/test_%s.py", {
            **rows_of(PY_TOOK, GONE, {
                "at_least": py_took("assert took >= 0.9"),
                "over": py_took("assert time.monotonic() - t0 > 0.9"),
                "operands_turned_round": py_took("assert 0.9 <= took"),
                "assert_greater_equal": py_took('self.assertGreaterEqual(took, 0.9, "gave up early")'),
                "assert_greater": py_took("self.assertGreater(took, 0.9)"),
                "assert_less_equal_turned_round": py_took("self.assertLessEqual(0.9, took)"),
                "elapsed_attribute": py_test("self.assertGreaterEqual(r.elapsed, 0.9)"),
                "a_floor_between_two_instants": py_test(
                    "epoch = time.time() + 2", "r = helper(epoch)",
                    'self.assertGreaterEqual(r.end_wall, epoch, "returned early")'),
            }),
            "a_floor_beside_a_ceiling_lists_once": (PY_TOOK + py_took(
                "self.assertGreaterEqual(took, 0.9)", "self.assertLess(took, 10)"), KEPT_ELAPSED),
        })

    def test_a_js_floor_on_elapsed_time_is_not_listed(self):
        self.assert_table("tests/%s.test.js", rows_of("", GONE, {
            "matcher_at_least": js_took("expect(%s).toBeGreaterThanOrEqual(90);" % JS_SINCE),
            "matcher_over": js_took("expect(%s).toBeGreaterThan(90);" % JS_SINCE),
            "compare": js_took("assert(%s >= 90);" % JS_SINCE),
            "operands_turned_round": js_took("assert.ok(90 <= %s);" % JS_SINCE),
        }))

    def test_a_swift_floor_on_elapsed_time_is_not_listed(self):
        self.assert_table("tests/%sTests.swift", rows_of("", GONE, {
            "xct_at_least": swift_took("XCTAssertGreaterThanOrEqual(%s, 0.9)" % SWIFT_SINCE),
            "xct_over": swift_took("XCTAssertGreaterThan(%s, 0.9)" % SWIFT_SINCE),
            "expect": swift_took("#expect(%s >= 0.9)" % SWIFT_SINCE),
            "operands_turned_round": swift_took("#expect(0.9 <= %s)" % SWIFT_SINCE),
        }))

    def test_a_python_ceiling_on_elapsed_time_stays_listed(self):
        self.assert_table("tests/test_%s.py", rows_of(PY_TOOK, KEPT_ELAPSED, {
            "at_least_turned_round": py_took("assert 5 >= took"),
            "assert_greater_turned_round": py_took("self.assertGreater(5, took)"),
            "chain_with_both": py_took("assert 0.9 <= took < 10"),
            "and_with_both": py_took("assert took >= 0.9 and took < 10"),
            "message_holds_a_floor": py_took('assert took < 10, "want >= 0.9"'),
            "unittest_message_holds_a_floor": py_took('self.assertLess(took, 10, "not >= 10")'),
            "negated_floor": py_took("assert not took >= 5"),
            "assert_false_of_a_floor": py_took("self.assertFalse(took > 5)"),
            "a_ceiling_at_an_instant": py_test(
                "epoch = time.time() + 2", "r = helper(epoch)", "self.assertLess(r.end_wall, epoch + 5)"),
            "an_instant_before_a_deadline": py_test(
                "epoch = time.time() + 2", "r = helper(epoch)", "self.assertGreaterEqual(epoch, r.end_wall)"),
        }))

    def test_a_js_ceiling_on_elapsed_time_stays_listed(self):
        self.assert_table("tests/%s.test.js", rows_of("", KEPT_ELAPSED, {
            "at_least_turned_round": js_took("assert(5000 >= %s);" % JS_SINCE),
            "message_holds_a_floor": js_took('assert(%s < 5000, "want >= 90");' % JS_SINCE),
            "negated_floor_matcher": js_took("expect(%s).not.toBeGreaterThan(5000);" % JS_SINCE),
            "both": js_took("assert(%s >= 90 && %s < 5000);" % (JS_SINCE, JS_SINCE)),
            "a_ceiling_over_a_start": js_took("assert.ok(t0 <= Date.now() && Date.now() <= t0 + 5000);"),
            "an_ordering_compare_equal_to_true": js_took("assert.equal(Date.now() < deadline, true);"),
            "an_ordering_compare_strictly_equal_to_true": js_took("assert.strictEqual(Date.now() < deadline, true);"),
            "to_be_on_a_difference": js_took("expect(%s).toBe(0);" % JS_SINCE),
            "assert_equal_on_a_difference": js_took("assert.equal(%s, 0);" % JS_SINCE),
            "a_difference_from_an_upper_case_start": src(
                "const T0 = Date.now();", "assert.equal(Math.floor(Date.now() - T0), 0);"),
        }))

    def test_a_swift_ceiling_on_elapsed_time_stays_listed(self):
        self.assert_table("tests/%sTests.swift", rows_of("", KEPT_ELAPSED, {
            "xct_greater_turned_round": swift_took("XCTAssertGreaterThan(5, %s)" % SWIFT_SINCE),
            "message_holds_a_floor": swift_took('#expect(%s < 5, "want >= 0.9")' % SWIFT_SINCE),
            "both": swift_took("#expect(%s >= 0.9 && %s < 5)" % (SWIFT_SINCE, SWIFT_SINCE)),
            "a_ceiling_over_a_start": swift_took("#expect(start <= Date() && Date() <= start + 5)"),
            "an_ordering_compare_equal_to_true": swift_took("XCTAssertEqual(Date() < deadline, true)"),
            "a_difference_of_force_unwraps": swift_test(
                "let a: Double? = CFAbsoluteTimeGetCurrent()", "let b: Double? = CFAbsoluteTimeGetCurrent()",
                "XCTAssertEqual(b! - a!, 0)"),
        }))


def py_bracket(assert_line):
    return py_test("before = int(time.time())", "stamp = make()", "after = int(time.time()) + 1", assert_line)


class BracketTest(TableCase):
    def test_a_value_between_two_clock_readings_is_not_listed(self):
        self.assert_table("tests/test_%s.py", rows_of(PY_TOOK, GONE, {
            "plain_assert": py_bracket("assert before <= stamp <= after"),
            "assert_true_with_a_message": py_bracket("self.assertTrue(before <= stamp[0][2] <= after, stamp)"),
            "bounds_with_slack_that_widens": py_test(
                "start = time.time()", "at = make()", "end = time.time()",
                "self.assertTrue(start - 60 <= at <= end + 60, at)"),
            "two_asserts_that_make_one_bracket": py_test(
                "low = int(time.time())", "exp = make()", "high = int(time.time())",
                "self.assertGreaterEqual(exp, low + LIFE - SLACK)",
                "self.assertLessEqual(exp, high + LIFE + SLACK)"),
        }))
    def test_a_js_value_between_two_clock_readings_is_not_listed(self):
        self.assert_table("tests/%s.test.js", rows_of("", GONE, {
            "both_bounds": src("const before = Date.now();", "const s = make();", "const after = Date.now();",
                               "assert.ok(before <= s && s <= after);"),
        }))
    def test_a_swift_value_between_two_clock_readings_is_not_listed(self):
        self.assert_table("tests/%sTests.swift", rows_of("", GONE, {
            "two_asserts_that_make_one_bracket": swift_test(
                "let before = ContinuousClock.now", "event()", "let after = ContinuousClock.now",
                "XCTAssertGreaterThanOrEqual(entries[0].offsetMs, Int(LaunchTrace.ms(before - launch)))",
                "XCTAssertLessThanOrEqual(entries[1].offsetMs, Int(LaunchTrace.ms(after - launch)) + 1)"),
            "both_bounds": swift_test("let before = Date()", "let s = make()", "let after = Date()",
                                      "#expect(before <= s && s <= after)"),
        }))

    def test_a_chain_that_is_no_bracket_stays_listed(self):
        self.assert_table("tests/test_%s.py", rows_of(PY_TOOK, KEPT_ELAPSED, {
            "upper_bound_only": py_bracket("assert stamp <= after"),
            "an_upper_half_with_slack_and_no_lower_half": py_test(
                "high = int(time.time())", "exp = make()", "self.assertLessEqual(exp, high + LIFE + SLACK)"),
            "bounds_with_slack_that_narrows": py_test(
                "start = time.time()", "at = make()", "end = time.time()",
                "self.assertTrue(start + 60 <= at <= end - 60, at)"),
            "a_difference_in_the_middle": py_bracket("assert 0 <= after - before <= 1"),
            "one_bound_is_a_number": py_bracket("assert before <= stamp <= 2000000000"),
            "fixed_bounds_around_a_duration": py_took("assert 0 <= took <= 5"),
            "a_ceiling_over_a_start": py_test("t0 = time.monotonic()", "assert t0 <= time.monotonic() <= t0 + 5"),
            "a_bound_under_an_end": py_test(
                "end = time.monotonic()", "stamp = make()", "assert end - 5 <= stamp <= end"),
            "the_value_reads_a_clock": py_test(
                "t0 = time.monotonic()", "t1 = time.monotonic()", "assert t0 <= time.monotonic() <= t1"),
        }))

# ---- a test clock that adds synthetic seconds to the real one ---------------------------------------

class MixedClockTest(FinderCase):
    def test_a_clock_that_adds_to_the_real_one_is_listed_and_a_synthetic_one_is_not(self):
        mixed = {
            "tests/test_wrapper.py": src(
                "import time", "", "def ahead(real):", "    def read():", "        return real() + skew()",
                "    return read", "", "time.monotonic = ahead(time.monotonic)"),
            "tests/test_lambda.py": src(
                "import time", "", "real = time.time", "time.time = lambda: real() + OFFSET[0]"),
        }
        clean = {
            "tests/test_synthetic.py": src("import time", "", "CLOCK = [0.0]", "time.monotonic = lambda: CLOCK[0]"),
            "tests/test_expiry.py": src(
                "import time", "", "def expiry():", "    return time.time() + 3600", "", "def test_it():",
                "    send(expires=expiry())"),
        }
        for rel, text in {**mixed, **clean}.items():
            self.put(rel, text)
        _, out = self.report()
        listed = {f["path"] for f in out["findings"] if f["category"] in ("sleep", "elapsed-assert")}
        self.assertEqual(listed, set(mixed))


# ---- an elapsed budget on a name that ends in ms, or on a clock read through a helper ----------------

class MillisecondBudgetTest(TableCase):
    def test_a_python_budget_on_milliseconds_is_listed_and_a_count_is_not(self):
        head = "from rig import rows\n"
        self.assert_table("tests/test_%s.py", {
            **rows_of(head, KEPT_ELAPSED, {
                "ms": py_test("host, ms = rows()[0]", "self.assertLess(ms, 5000)"),
                "ms_under_a_product": py_test("host, ms = rows()[0]", "self.assertLess(ms, WAIT * 500)"),
                "a_suffix": py_test("took_ms = rows()", "assert took_ms < 150"),
                "a_key": py_test("step = rows()", 'self.assertTrue(1 <= step["ms"] <= 1000, step)'),
                "a_field_of_what_a_call_gave": py_test(
                    "result = bench()", "took_ms = result.took_ms", "assert took_ms < 501"),
                "a_clock_difference_in_ms": py_test(
                    "import time", "t0 = time.monotonic()", "took_ms = (time.monotonic() - t0) * 1000",
                    "assert took_ms < 1000"),
            }),
            **rows_of(head, GONE, {
                "a_floor": py_test("ms = rows()", "self.assertGreaterEqual(ms, DELAY * 800)"),
                "words_that_only_end_in_those_letters": py_test(
                    "items, params = rows()", "self.assertLess(len(items), 5)", "self.assertLess(params, 3)"),
                "an_exact_value": py_test("row = rows()", "self.assertEqual(row.ms, 12)"),
                "a_setting_of_an_imported_config": py_test("from app import cfg", "assert cfg.debounce_ms < 1000"),
                "a_name_filled_from_an_imported_config": py_test(
                    "from app import cfg", "wait_ms = cfg.debounce_ms", "assert wait_ms < 1000"),
                "a_number_the_case_wrote": py_test("delay_ms = 200", "self.assertLess(delay_ms, 1000)"),
                "a_key_of_a_dict_of_numbers": py_test(
                    'opts = {"timeout_ms": 250}', 'assert opts["timeout_ms"] <= 1000'),
            }),
        })

    def test_a_swift_elapsed_budget_is_listed_and_a_count_is_not(self):
        helper = src("private func seconds(since start: ContinuousClock.Instant) -> Double {",
                     "    let d = ContinuousClock.now - start", "    return Double(d.components.seconds)", "}")
        self.assert_table("tests/%sTests.swift", {
            **rows_of(helper, KEPT_ELAPSED, {
                "a_bound_named_in_ms": swift_test(
                    "let worst = await probe.stop()", "XCTAssertLessThan(worst, Self.md5BoundMs)"),
                "a_clock_read_through_a_helper": swift_test(
                    "let start = ContinuousClock.now", "store.flush()", "let flushWait = seconds(since: start)",
                    "XCTAssertLessThan(flushWait, bound)"),
                "a_value_named_in_ms": swift_test("let elapsedMs = probe.read()", "#expect(elapsedMs < 250)"),
            }),
            **rows_of(helper, GONE, {
                "a_floor": swift_test("let elapsedMs = probe.read()", "XCTAssertGreaterThan(elapsedMs, 50)"),
                "a_count": swift_test("XCTAssertLessThan(rows.count, maxItems)"),
            }),
        })


# ---- the finder's own work, counted and never timed -------------------------------------------------

def in_process(root):
    """The finder's module, after a run of its main in this process, so a case can count what it does."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import find_time_pinned as finder
    with contextlib.redirect_stdout(io.StringIO()):
        finder.main([root])
    return finder


class WorkTest(FinderCase):
    def nodes_visited(self, text):
        """(nodes the run indexed, read from the index or asked of `ast`, nodes of the file)."""
        self.put("tests/test_work.py", text)
        finder = in_process(os.path.join(self.root, "none"))
        index, real, seen = finder.index_tree, ast.iter_child_nodes, [0]

        class Children(dict):
            def __getitem__(self, key):
                seen[0] += 1
                return dict.__getitem__(self, key)

        def indexing(tree):
            order, children = index(tree)
            seen[0] += len(order)
            return order, Children(children)

        def counting(node):
            for child in real(node):
                seen[0] += 1
                yield child

        with mock.patch.object(finder, "index_tree", indexing), mock.patch.object(ast, "iter_child_nodes", counting):
            in_process(self.root)
        return seen[0], sum(1 for _ in ast.walk(ast.parse(text)))

    def test_a_file_is_walked_a_small_number_of_times(self):
        lines = ["import time", ""]
        for i in range(40):
            lines += ["def outer_%d():" % i, "    def mid():", "        def inner():",
                      "            return time.monotonic()", "        return inner()", "    took = mid() - 1",
                      "    assert took < %d" % i, "    time.sleep(1)", ""]
        seen, nodes = self.nodes_visited(src(*lines))
        self.assertGreaterEqual(seen, nodes, "scope: the count missed the walk")
        self.assertLessEqual(seen, 6 * nodes, "%d node visits for a file of %d nodes" % (seen, nodes))

    def test_a_file_with_no_word_of_a_wait_or_a_clock_is_not_walked(self):
        seen, nodes = self.nodes_visited(src(*["def add_%d(a, b):\n    return a + b\n" % i for i in range(40)]))
        self.assertEqual(seen, 0, "a file that can hold no finding was walked (%d visits, %d nodes)" % (seen, nodes))

    def test_retries_in_many_unclosed_calls_are_read_in_one_pass(self):
        rel = "tests/a.test.ts"
        self.put(rel, 'import "vitest";\n' + "it(" * 1500 + "\n// retry\n")
        finder = in_process(os.path.join(self.root, "none"))
        real, scanned = finder.find_close, [0]

        def counting(m, i):
            end = real(m, i)
            scanned[0] += (end if end >= 0 else len(m)) - i
            return end

        with mock.patch.object(finder, "find_close", counting):
            in_process(self.root)
        size = os.path.getsize(os.path.join(self.root, rel))
        self.assertLessEqual(scanned[0], 10 * size,
                             "bracket scans read %d characters of a %d character file" % (scanned[0], size))

    def test_a_line_of_many_package_script_flags_ends(self):
        self.put(".github/workflows/long.yml", src(
            "jobs:", "  e2e:", "    steps:", "      - run: " + "npm -a " * 40000 + "--retries=2"))
        try:
            proc = subprocess.run([sys.executable, MODULE, self.root], capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("hung on one long line: the script-run pattern scans it once from each start")
        self.assertIn(proc.returncode, (0, 1), proc.stderr[-300:])

    def test_a_check_tool_with_no_extension_has_its_first_line_read_once(self):
        self.put("bin/screen-check", PY_HEAD + src("x = 1"))
        real, opened = open, []

        def counting(path, *args, **kw):
            if str(path).endswith("screen-check"):
                opened.append(path)
            return real(path, *args, **kw)

        with mock.patch("builtins.open", counting):
            in_process(self.root)
        self.assertTrue(opened, "scope: the file was never opened")
        # one first-line read, the scan and the retry read
        self.assertLessEqual(len(opened), 3, "the file was opened %d times" % len(opened))


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(RUN_FOLDER, ignore_errors=True)
