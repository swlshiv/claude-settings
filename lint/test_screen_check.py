#!/usr/bin/env python3
"""Tests for bin/screen-check, the shared iPhone screen check. No case boots a simulator.

The command runs as a copy inside the case folder, with fakes beside it and first on PATH: sim-test, duo-fold, hinge, xcrun,
compile-queue and sleep. A command that looks for a sibling tool in its own folder therefore finds the fake too. Each fake
keeps the simulator's state in files and logs its call. A fake picture holds only the screen's look, never the pose or the
theme, so a passing run also shows that poses and themes are never compared with each other.

The contract: `screen-check [--list] [--screen NAME] [--pose P] [--theme T]` in a repo with .claude/screens-ios.json. Exit 0 only when
every picture is there. The last line of a run names the picture folder.
"""
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402
import _test_temp  # noqa: E402

TOOL = os.path.join(ROOT, "bin", "screen-check")
RUN = _test_temp.run_folder()
BUNDLE = "com.example.fixture"
# Screen "alpha" opens by launch arguments and is shot in every pose and theme. "bravo" opens by a deep link, once.
ALPHA_KEY = "-screen alpha"
BRAVO_KEY = "fixture://bravo"

# One program for every fake: it acts by the name it was started as.
FAKE = r'''
import hashlib, json, os, signal, struct, sys, time, zlib
state = os.environ["FAKE_STATE"]
name = os.path.basename(sys.argv[0])
args = sys.argv[1:]

def path(key):
    return os.path.join(state, key)

def get(key, default=""):
    try:
        with open(path(key)) as f:
            return f.read()
    except OSError:
        return default

def put(key, value):
    with open(path(key), "w") as f:
        f.write(value)

with open(path("calls.log"), "a") as f:
    f.write(json.dumps([name] + args) + "\n")

ANGLES = {"folded": "0.0", "half": "90.0", "open": "180.0", "close": "0.0"}

def pose(udid):
    if udid != "UDID-duo":
        return "pro"
    return {"0.0": "folded", "90.0": "half", "180.0": "open"}[get("angle")]

def encode(rows, kind):
    """A real RGB png of `rows` (bytes of pixels): row 0 stored under filter 0, each later row under filter `kind`."""
    def guess(f, a, b, c):
        if f == 4:
            near = a + b - c
            return min((a, b, c), key=lambda v: abs(near - v))  # min keeps the first on a tie: a, b, c
        return (0, a, b, (a + b) // 2)[f]
    packed, above = b"", bytes(len(rows[0]))
    for at, row in enumerate(rows):
        f = kind if at else 0
        packed += bytes([f]) + bytes(
            (row[i] - guess(f, row[i - 3] if i >= 3 else 0, above[i], above[i - 3] if i >= 3 else 0)) & 255
            for i in range(len(row)))
        above = row
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    size = struct.pack(">IIBBBBB", len(rows[0]) // 3, len(rows), 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", size) + chunk(b"IDAT", zlib.compress(packed))
            + chunk(b"IEND", b""))

def drawn(spec):
    """A 20x100 screen of one colour with the named parts. "marks": the status bar's own marks, in rows 2 to 4. "top":
    content in the top quarter under the status bar. "patch": content in row 50. "zeros": each row from 50 down is what a
    row of zero bytes under the average filter decodes to, below a flat row."""
    flat, ink = bytes((200, 100, 50)), bytes((10, 20, 30))
    rows = [flat * 20 for _ in range(100)]
    def paint(first, last):
        for y in range(first, last):
            rows[y] = flat * 2 + ink * 8 + flat * 10
    for part in spec.get("parts", []):
        if part == "marks":
            paint(2, 5)
        elif part == "top":
            paint(14, 22)
        elif part == "patch":
            paint(50, 51)
        elif part == "zeros":
            for y in range(50, 100):
                row = bytearray(60)
                for i in range(60):
                    row[i] = ((row[i - 3] if i >= 3 else 0) + rows[y - 1][i]) // 2
                rows[y] = bytes(row)
    return encode(rows, spec.get("filter", 0))

def png(look):
    """A real RGB png. A dict look is drawn (see `drawn`). A word look is 4x4: two colours taken from the word, or one
    colour for the word "blank"."""
    if isinstance(look, dict):
        return drawn(look)
    digest = hashlib.sha256(look.encode()).digest()
    first, second = digest[:3], digest[:3] if look == "blank" else digest[3:6]
    return encode([(first if y < 2 else second) * 4 for y in range(4)], 0)

def broken(what):
    """True when `what` is the restore step this case breaks, and the last picture of the run has been taken."""
    return os.environ.get("FAKE_BROKEN_RESTORE") == what and get("taken-open|dark") == "1"

def tick(seconds):
    """Move the synthetic clock, in a case that has one (FAKE_CLOCK: the seconds one screenshot takes)."""
    if os.environ.get("FAKE_CLOCK"):
        put("clock", str(float(get("clock", "0")) + seconds))

def shoot(udid, target, display=""):
    now = [pose(udid), get("theme-" + udid)]
    screen = get("screen-" + udid)
    tick(float(os.environ.get("FAKE_CLOCK", "0")))
    if now == os.environ.get("FAKE_FAIL_SHOT", "").split("|"):
        put("failed", "|".join(now))
        sys.exit(1)
    if [screen] + now == os.environ.get("FAKE_SKIP_SHOT", "").split("|"):
        put("skipped", "|".join([screen] + now))
        sys.exit(0)
    put("taken-" + "|".join(now), "1")
    look = json.loads(os.environ.get("FAKE_LOOKS", "{}")).get(screen, screen or "home")
    # FAKE_TAKES: the looks of one picture's successive takes, the last one from then on. The picture is named by its
    # file, or by what it shows: screen|pose|theme.
    plan = json.loads(os.environ.get("FAKE_TAKES", "{}"))
    key = os.path.basename(target) if os.path.basename(target) in plan else "|".join([screen] + now)
    counter = "takes-" + hashlib.sha256(key.encode()).hexdigest()
    take = int(get(counter, "0")) + 1
    put(counter, str(take))
    looks = plan.get(key)
    if looks:
        look = looks[min(take, len(looks)) - 1]
    if look == "fail":  # this one screenshot fails
        sys.exit(1)
    if now == os.environ.get("FAKE_TERM_SHOT", "").split("|") and take >= int(os.environ.get("FAKE_TERM_TAKE", "1")):
        put("failed", "|".join(now))
        os.kill(os.getppid(), signal.SIGTERM)  # what sim-test does when the hold ends
        sys.exit(1)
    if display == "--display=LCD" and os.environ.get("FAKE_STALE_OUTER"):
        look = "stale"  # the outer screen never updates
    with open(target, "wb") as f:
        f.write(b"not a png " + screen.encode() if look == "garbage" else png(look))

if name == "sleep":
    tick(float(args[0]))
    sys.exit(0)
elif name == "compile-queue":
    rest = args[1:]
    if rest[:1] == ["--"]:
        rest = rest[1:]
    os.environ["FAKE_IN_QUEUE"] = "1"
    os.execvp(rest[0], rest)
elif name == "sim-test":
    role = args[args.index("--device") + 1] if "--device" in args[:args.index("--") if "--" in args else len(args)] else "duo"
    os.environ["SIM_TEST_UDID"] = "UDID-" + role
    put("clock-start-" + role, get("clock", "0"))
    interrupt = os.environ.get("FAKE_INTERRUPT")
    if interrupt:
        got = []
        for which in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(which, lambda number, frame: got.append(number))
        os.kill(os.getppid(), getattr(signal, interrupt))
        end = time.monotonic() + 20
        while not got and time.monotonic() < end:
            time.sleep(0.05)
        if got:
            time.sleep(1)  # a cleanup that outlasts a quick kill
            put("cleaned", "1")
        sys.exit(130)
    if "--" in args:
        cmd = args[args.index("--") + 1:]
        os.execvp(cmd[0], cmd)
    print("sim-test: holding UDID-%s as pid %d for 300s" % (role, os.getpid()), flush=True)
    time.sleep(60)
elif name == "duo-fold":
    if broken("fold"):
        sys.exit(1)
    put("angle", ANGLES[args[1]])
elif name == "hinge":
    rest = args[2:] if args[:1] == ["-d"] else args
    udid = args[1] if args[:1] == ["-d"] else "UDID-duo"
    if rest[0] == "get":
        print(get("angle"))
    elif rest[0] == "posture":
        print(pose(udid))
    elif rest[0] == "screenshot":
        shoot(udid, rest[1])
    else:
        put("angle", ANGLES[rest[0]])
elif name == "xcrun":
    cmd, rest = args[1], args[2:]
    plain = [a for a in rest if not a.startswith("--")]
    if cmd == "launch":
        udid = plain[0]
        at = rest.index(udid)
        screen = " ".join(rest[at + 2:])
        crashed = screen == os.environ.get("FAKE_CRASH")
        put("screen-" + udid, screen)
        put("running-" + udid, "" if crashed else "1")
        print("%s: %s" % (rest[at + 1], 999999999 if crashed else os.environ["FAKE_LIVE_PID"]))
    elif cmd == "terminate":
        was = get("running-" + rest[0])
        put("screen-" + rest[0], "")
        put("running-" + rest[0], "")
        sys.exit(0 if was else 3)
    elif cmd == "spawn" and "list" in rest:
        if get("running-" + rest[0]):
            print("%s\t0\tUIKitApplication:com.example.fixture[1]" % os.environ["FAKE_LIVE_PID"])
    elif cmd == "openurl":
        put("screen-" + rest[0], rest[1])
        put("running-" + rest[0], "1")  # a link starts the app too
    elif cmd == "install":
        if not os.path.isdir(rest[1]):
            sys.exit(1)
        put("installed-" + rest[0], "1")
    elif cmd == "uninstall":
        if broken("uninstall"):
            sys.exit(1)
        put("installed-" + rest[0], "")
    elif cmd == "ui" and rest[1] == "appearance":
        if len(rest) == 2:
            print(get("theme-" + rest[0]))
        elif rest[2] == os.environ.get("FAKE_NO_THEME") or broken("appearance") and rest[2] == "light":
            sys.exit(1)
        else:
            put("theme-" + rest[0], rest[2])
    elif cmd == "ui" and rest[1] == "content_size":
        udid = rest[0]
        if len(rest) == 2:  # a read; a new size shows from read number FAKE_SIZE_LAG + 1 after the set
            if os.environ.get("FAKE_SIZE_FAIL"):
                sys.exit(1)
            reads = int(get("size-reads-" + udid, "0"))
            put("size-reads-" + udid, str(reads + 1))
            new = get("size-new-" + udid)
            print(new if new and reads >= int(os.environ.get("FAKE_SIZE_LAG", "0")) else get("size-" + udid))
        elif not os.environ.get("FAKE_SIZE_KEEP"):
            put("size-new-" + udid, rest[2])
            put("size-reads-" + udid, "0")
    elif cmd == "status_bar":
        if rest[1] == "clear" and broken("status_bar"):
            sys.exit(1)
        put("statusbar-" + rest[0], "1" if rest[1] == "override" else "")
    elif cmd == "io":
        shoot(rest[0], rest[-1], next((a for a in rest if a.startswith("--display=")), ""))
    elif cmd == "list":
        print(json.dumps({"devices": {}}) if "-j" in rest or "--json" in rest else
              "== Devices ==\n    iPhone Duo (UDID-duo) (Booted)\n    iPhone 18 Pro (UDID-pro) (Booted)")
'''
FAKES = ("sim-test", "duo-fold", "hinge", "xcrun", "compile-queue", "sleep")

# The synthetic clock: bin/screen-check alone reads as time.monotonic and time.time only what the fakes say has passed, so
# a slow machine moves it by nothing. Its pauses are the fake `sleep`. The hang stop of its children keeps the real clock.
CLOCK = r'''
import os, sys, time

def synthetic(real):
    def read():
        if not sys._getframe(1).f_code.co_filename.endswith("screen-check"):
            return real()
        try:
            with open(os.path.join(os.environ["FAKE_STATE"], "clock")) as f:
                return float(f.read())
        except (OSError, ValueError):
            return 0.0
    return read

time.monotonic, time.time = synthetic(time.monotonic), synthetic(time.time)
'''


class Case:
    """One case folder: the fake simulator's state, the fakes, a copy of the command, and a repo with two screens."""

    def __init__(self, name, angle="180.0", theme="light", screens=None, build=None):
        self.dir = os.path.join(RUN, re.sub(r"\W+", "-", name))
        shutil.rmtree(self.dir, ignore_errors=True)
        self.state = os.path.join(self.dir, "state")
        self.bin = os.path.join(self.dir, "tool", "bin")
        self.repo = os.path.join(self.dir, "repo")
        for folder in (self.state, self.bin, os.path.join(self.repo, ".claude"), os.path.join(self.dir, "tmp"),
                       os.path.join(self.dir, "home")):
            os.makedirs(folder)
        os.symlink(os.path.join(ROOT, "hooks"), os.path.join(self.dir, "tool", "hooks"))
        for fake in FAKES:
            target = os.path.join(self.bin, fake)
            with open(target, "w") as f:
                f.write("#!%s\n%s" % (sys.executable, FAKE))
            os.chmod(target, 0o755)
        self.command = os.path.join(self.bin, "screen-check")
        shutil.copy(TOOL, self.command)
        self.write("angle", angle)
        for udid in ("UDID-duo", "UDID-pro"):
            self.write("theme-" + udid, theme)
            self.write("size-" + udid, "accessibility-medium")  # the size a device kept from before its last boot
        config = {
            "build": build or 'mkdir -p build/Fixture.app && echo "queued=$FAKE_IN_QUEUE" >> "$FAKE_STATE/build.log"',
            "app": "build/Fixture.app",
            "bundle": BUNDLE,
            "screens": [
                {"name": "alpha", "args": ["-screen", "alpha"]},
                {"name": "bravo", "link": BRAVO_KEY, "once": True},
            ] if screens is None else [{"name": n, "args": ["-screen", n], "once": n.startswith("once")} for n in screens],
        }
        with open(os.path.join(self.repo, ".claude", "screens-ios.json"), "w") as f:
            json.dump(config, f)
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def write(self, key, value):
        with open(os.path.join(self.state, key), "w") as f:
            f.write(value)

    def read(self, key):
        try:
            with open(os.path.join(self.state, key)) as f:
                return f.read()
        except OSError:
            return ""

    def calls(self):
        return [json.loads(line) for line in self.read("calls.log").splitlines()]

    def run(self, *args, **fake):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SIM_", "DUO_", "SCREEN_", "FAKE_", "GIT_"))}
        env.update(PATH=self.bin + os.pathsep + env["PATH"], FAKE_STATE=self.state, HOME=os.path.join(self.dir, "home"),
                   CLAUDE_CONFIG_DIR=os.path.join(self.dir, "home", ".claude"), TMPDIR=os.path.join(self.dir, "tmp"),
                   HINGE=os.path.join(self.bin, "hinge"), FAKE_LIVE_PID=str(os.getpid()))
        env.update(fake)
        if "FAKE_CLOCK" in fake:
            folder = os.path.join(self.dir, "clock")
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "sitecustomize.py"), "w") as f:
                f.write(CLOCK)
            env["PYTHONPATH"] = folder
        code, out, stopped = _nowindow.run_until_hang(
            [self.command, *args], cwd=self.repo, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        assert not stopped, "screen-check hung: %s\n%s" % (stopped, out)
        return code, out

    def takes(self, picture):
        """Where in the calls each screenshot of the named picture is."""
        return [at for at, c in enumerate(self.calls())
                if c[:3] == ["xcrun", "simctl", "io"] and os.path.basename(c[-1]) == picture]

    def pictures(self, out):
        """The pngs under the folder the last line names, or None when that line names no folder."""
        last = (out.strip().splitlines() or [""])[-1]
        for found in re.finditer(r"/.*", last):
            folder = found.group(0).rstrip(" .:'\")")
            if os.path.isdir(folder):
                self.folder = folder
                return [os.path.join(d, n) for d, _, names in os.walk(folder) for n in names if n.endswith(".png")]
        return None


def constant(name, default):
    """A number of bin/screen-check: STILL, the takes in a row that must be one picture, or RETAKES, the most takes of one
    picture beyond those."""
    loader = importlib.machinery.SourceFileLoader("screen_check_under_test", TOOL)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return getattr(module, name, default)


class ScreenCheck(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(TOOL), "no command at bin/screen-check")

    def timed(self, out):
        """The one `timed:` line of a run of one device, and the seconds and takes it lists."""
        lines = [line for line in out.splitlines() if "timed:" in line]
        self.assertEqual(len(lines), 1, "not one `timed:` line:\n" + out[-2000:])
        return lines[0], re.findall(r"(\d+\.\d)/(\S+)", lines[0])

    def test_the_timed_line_counts_and_times_the_pictures(self):
        still = constant("STILL", 3)
        pro = ("--pose", "pro", "--theme", "light")
        # The outer screen's two takes before the pictures of the Duo are no pictures.
        case = Case("timed-outer")
        code, out = case.run("--pose", "folded", "--theme", "light", "--screen", "alpha", FAKE_CLOCK="10")
        self.assertEqual(code, 0, out)
        self.assertGreaterEqual(len(case.takes(".outer-after.png")), still, "no outer-screen takes:\n" + out)
        line, listed = self.timed(out)
        with self.subTest("outer-not-listed"):
            self.assertEqual(len(listed), 2, "not the home screen and one picture alone: " + line)
        with self.subTest("outer-not-first"):
            first = re.search(r"first[^;\d]*(\d+) s", line)
            self.assertIsNotNone(first, line)
            # Three pictures' takes, the outer screen's two and the home screen's, end before the first picture does.
            self.assertGreaterEqual(int(first.group(1)), 3 * still * 10, "an outer-screen take is the first: " + line)

        # The outer screen's screenshots each fail once, so its takes are slower than a picture's. Their times are no
        # picture's budget: the first picture, drawn late, keeps its takes.
        case = Case("timed-outer-budget", screens=["s%d" % n for n in range(10)])
        code, out = case.run("--pose", "folded", "--theme", "light", FAKE_CLOCK="10", FAKE_TAKES=json.dumps(
            {".outer-before.png": ["fail", "home"] * still, ".outer-after.png": ["fail", "app"] * still,
             "-screen s0|folded|light": ["blank"] * constant("RETAKES", 10) + ["app"]}))
        with self.subTest("outer-not-budgeted"):
            self.assertEqual(code, 0, "the outer screen's takes cost a picture its own:\n" + out[-2000:])
            self.assertEqual(len(case.takes("folded-light-s0.png")), still + constant("RETAKES", 10), out[-2000:])

        # A stop during the outer-screen takes: none of them is a picture.
        case = Case("timed-outer-stop")
        code, out = case.run("--pose", "folded", "--theme", "light", FAKE_TERM_SHOT="folded|light")
        self.assertEqual(case.read("failed"), "folded|light", out)
        self.assertEqual(case.takes(".home.png"), [], "the stop came after the outer-screen takes:\n" + out)
        line, listed = self.timed(out)
        with self.subTest("outer-stop-not-listed"):
            self.assertEqual(listed, [], "an outer-screen take is listed as a picture: " + line)

        # Two pictures of three are drawn late, so their time to the last take is not their time to the third.
        case = Case("timed-median")
        late = ["blank"] * 5 + ["app"]
        code, out = case.run(*pro, FAKE_CLOCK="10", FAKE_TAKES=json.dumps(
            {ALPHA_KEY + "|pro|light": late, BRAVO_KEY + "|pro|light": ["blank"] * 5 + ["other"]}))
        self.assertEqual(code, 0, out)
        line, listed = self.timed(out)
        with self.subTest("median"):
            self.assertEqual(sorted(int(takes) > still for _, takes in listed), [False, True, True], line)
            median = re.search(r"median (\d+\.\d) s", line)
            self.assertIsNotNone(median, line)
            self.assertEqual(median.group(1), "%.1f" % sorted(float(s) for s, _ in listed)[1],
                             "the median is not that of the listed times: " + line)

        # A theme that fails leaves the run with no take at all.
        case = Case("timed-nothing")
        code, out = case.run("--pose", "pro", "--theme", "dark", FAKE_NO_THEME="dark")
        self.assertNotEqual(code, 0, out)
        line, listed = self.timed(out)
        self.assertEqual(listed, [], "something was timed: " + line)
        with self.subTest("nothing-timed"):
            self.assertNotRegex(line, r"median[^;\d]*\d", "an estimate is printed as a median")
            self.assertRegex(line, r"(?i)\b(nothing|none|no)\b|not timed", "the line does not say that nothing was timed")

        # A picture whose screenshot fails is listed beside the home screen's.
        case = Case("timed-failed")
        code, out = case.run(*pro, "--screen", "bravo", FAKE_TAKES=json.dumps({"pro-light-bravo.png": ["fail"]}))
        self.assertIn("missing: pro-light-bravo.png", out)
        line, listed = self.timed(out)
        with self.subTest("failed-take-listed"):
            self.assertEqual(len(listed), 2, "the failed take is not listed: " + line)

    def assert_left_as_found(self, case, angle, theme):
        self.assertEqual(case.read("angle"), angle, "the Duo's fold was not restored")
        for udid in ("UDID-duo", "UDID-pro"):
            self.assertEqual(case.read("theme-" + udid), theme, "the theme of %s was not restored" % udid)
            self.assertEqual(case.read("statusbar-" + udid), "", "the status bar of %s is still overridden" % udid)
            self.assertEqual(case.read("installed-" + udid), "", "the app is still installed on %s" % udid)

    def test_list_names_each_picture_and_starts_nothing(self):
        for args, alpha, bravo, themes in (
            ((), 8, 1, None),
            (("--screen", "alpha"), 8, 0, None),
            (("--screen", "alpha", "--theme", "dark"), 4, 0, "dark"),
            (("--pose", "pro"), 2, 1, None),
            (("--pose", "folded"), 2, 1, None),
            (("--pose", "half"), 2, 1, None),
            (("--pose", "open"), 2, 1, None),
        ):
            with self.subTest(args=args):
                case = Case("list" + "".join(args))
                code, out = case.run("--list", *args)
                self.assertEqual(code, 0, out)
                lines = [line for line in out.splitlines() if "alpha" in line or "bravo" in line]
                self.assertEqual(sum("alpha" in line for line in lines), alpha, "wrong number of alpha pictures:\n" + out)
                self.assertEqual(sum("bravo" in line for line in lines), bravo, "wrong number of pictures of the once screen:\n" + out)
                self.assertEqual(len(set(lines)), alpha + bravo, "two pictures share one line:\n" + out)
                if "--pose" in args:
                    pose = args[args.index("--pose") + 1]
                    self.assertFalse([line for line in lines if pose not in line], "the pose filter let another pose through")
                if themes:
                    self.assertFalse([line for line in lines if "light" in line], "the theme filter let light through")
                self.assertEqual(case.calls(), [], "--list started a tool")
                self.assertEqual(case.read("build.log"), "", "--list ran the build")

    def test_an_unknown_pose_stops_with_a_message(self):
        case = Case("pose")
        code, out = case.run("--pose", "tent")
        self.assertNotEqual(code, 0, "an unknown pose passed:\n" + out)
        self.assertRegex(out, r"tent[^\n]*pro[^\n]*folded[^\n]*half[^\n]*open")
        self.assertEqual(case.calls(), [], "an unknown pose started a tool")

    def test_an_outer_screen_that_never_updates_fails_the_run(self):
        case = Case("outer")
        code, out = case.run("--screen", "alpha", FAKE_STALE_OUTER="1")
        self.assertNotEqual(code, 0, "exit 0 with a stale outer screen:\n" + out)
        self.assertIn("outer screen does not show the app", out)

        # One that updates late: an unchanged picture is not taken, however still it holds.
        case = Case("outer-late")
        code, out = case.run("--screen", "alpha",
                             FAKE_TAKES=json.dumps({".outer-after.png": ["home", "home", "home", "app"]}))
        self.assertEqual(code, 0, out)
        still = constant("STILL", 3)
        self.assertEqual(len(case.takes(".outer-after.png")), 3 + still, "not taken until it changed and held still:\n" + out)
        self.assertEqual(len(case.takes(".outer-before.png")), still, "the picture before the launch did not hold still")

    def test_a_full_run_takes_every_picture_and_leaves_the_simulators_as_found(self):
        case = Case("full")
        code, out = case.run()
        self.assertEqual(code, 0, out)
        pictures = case.pictures(out)
        self.assertIsNotNone(pictures, "the last line names no folder:\n" + out)
        self.assertEqual(len(pictures), 9, "not one file per picture: %s" % pictures)
        self.assertFalse(os.path.realpath(case.folder).startswith(os.path.realpath(case.repo) + os.sep),
                         "the pictures are inside the repo")
        self.assertEqual(case.read("build.log"), "queued=1\n", "the build did not run once under compile-queue")
        simctl = [c[2] for c in case.calls() if c[0] == "xcrun" and len(c) > 2]
        self.assertFalse({"create", "delete", "boot"} & set(simctl), "the command boots or creates simulators itself")
        self.assertIn("half", [c[-1] for c in case.calls() if c[0] == "duo-fold"], "half open was not folded by duo-fold")
        folds = [c[-1] for c in case.calls() if c[0] == "duo-fold"]
        self.assertEqual(folds[:3], ["folded", "open", "folded"], "the first close was not followed by an open and a close")
        self.assert_left_as_found(case, "180.0", "light")
        for udid in ("UDID-duo", "UDID-pro"):
            with self.subTest("text-size", udid=udid):
                self.assert_size_set_before_the_first_picture(case, udid)
        with self.subTest("text-size-not-restored"):
            sets = [c[-1] for c in case.calls() if c[1:3] == ["simctl", "ui"] and c[4:5] == ["content_size"] and len(c) > 5]
            self.assertEqual(set(sets), {"large"}, "a text size other than large was set")
        with self.subTest("takes"):
            for picture in pictures:
                self.assertEqual(len(case.takes(os.path.basename(picture))), constant("STILL", 3),
                                 "a picture drawn at once was not taken until it held still: %s" % picture)
        with self.subTest("pauses"):
            self.assert_pauses_only_between_takes(case)

    def assert_size_set_before_the_first_picture(self, case, udid, reads=1):
        """`large` is set on the device and then read `reads` times or more, all before its first screenshot."""
        calls = case.calls()
        read = ["xcrun", "simctl", "ui", udid, "content_size"]
        self.assertIn(read + ["large"], calls, "the text size was never set to large on " + udid)
        first = next(at for at, c in enumerate(calls) if c[:4] == ["xcrun", "simctl", "io", udid])
        at = calls.index(read + ["large"])
        self.assertGreaterEqual(calls[at:first].count(read), reads,
                                "the size was not set and read back before the first picture of " + udid)

    def test_a_text_size_that_does_not_read_large_fails_the_run_and_a_late_one_passes(self):
        one = ("--pose", "pro", "--theme", "light", "--screen", "bravo")
        for label, fake, named in (("kept-old", {"FAKE_SIZE_KEEP": "1"}, "accessibility-medium"),
                                   ("unreadable", {"FAKE_SIZE_FAIL": "1"}, None)):
            with self.subTest(label):
                case = Case("size-" + label)
                code, out = case.run(*one, **fake)
                self.assertNotEqual(code, 0, "exit 0 with a text size that does not read large:\n" + out)
                self.assertRegex(out, r"(?i)text size|content.?size", "no line says that the text size is the cause")
                if named:
                    self.assertIn(named, out, "no line names the size that was read")
        with self.subTest("second-read"):
            case = Case("size-late")
            code, out = case.run(*one, FAKE_SIZE_LAG="1")
            self.assertEqual(code, 0, "a size that shows on the second read failed the run:\n" + out)
            self.assertEqual(len(case.pictures(out) or []), 1, out)
            self.assert_size_set_before_the_first_picture(case, "UDID-pro", reads=2)

    def assert_pauses_only_between_takes(self, case):
        """Each sleep stands between two screenshots of one file, with nothing that changes the screen between them."""
        calls = case.calls()
        shots = [at for at, c in enumerate(calls) if c[:3] == ["xcrun", "simctl", "io"]]
        sleeps = [at for at, c in enumerate(calls) if c[0] == "sleep"]
        self.assertTrue(sleeps, "no pause between two takes")
        stray = []
        for at in sleeps:
            first = max((n for n in shots if n < at), default=None)
            second = min((n for n in shots if n > at), default=None)
            between = [] if first is None or second is None else calls[first + 1:second]
            moved = [c for c in between if c[0] == "duo-fold" or c[1:3] in (
                ["simctl", "terminate"], ["simctl", "launch"], ["simctl", "openurl"], ["simctl", "ui"])]
            if (not between or moved or os.path.basename(calls[first][-1]) != os.path.basename(calls[second][-1])
                    or [c[0] for c in between].count("sleep") != 1):
                stray.append((at, calls[at], calls[at - 1]))
        self.assertEqual(stray[:5], [], "a sleep outside the picture loop (%d of %d)" % (len(stray), len(sleeps)))
        self.assertEqual({tuple(calls[at][1:]) for at in sleeps}, {("1",)}, "a pause is one second")

    def test_a_missing_picture_fails_the_run_and_names_the_screen(self):
        case = Case("missing")
        code, out = case.run(FAKE_SKIP_SHOT="%s|half|dark" % ALPHA_KEY)
        self.assertEqual(case.read("skipped"), "%s|half|dark" % ALPHA_KEY, "the run never reached the missing picture:\n" + out)
        self.assertNotEqual(code, 0, "exit 0 with a picture missing:\n" + out)
        self.assertRegex(out, r"(?i)(fail|miss|no picture)[^\n]*alpha|alpha[^\n]*(fail|miss|no picture)")

        # One screenshot that fails is tried once more, at the first take or after a good one.
        one = ("--pose", "pro", "--theme", "light", "--screen", "bravo")
        for label, looks in (("first", ["fail", "app"]), ("after-a-good-one", ["app", "fail", "app"])):
            with self.subTest(label):
                case = Case("failed-once-" + label)
                code, out = case.run(*one, FAKE_TAKES=json.dumps({"pro-light-bravo.png": looks}))
                self.assertEqual(code, 0, "one failed screenshot ended the takes:\n" + out)
                self.assertEqual(len(case.pictures(out) or []), 1, "the picture was lost:\n" + out)
        # One that fails every time still ends the takes.
        case = Case("failed-always")
        code, out = case.run(*one, FAKE_TAKES=json.dumps({"pro-light-bravo.png": ["fail"]}))
        self.assertNotEqual(code, 0, "exit 0 with no screenshot:\n" + out)
        self.assertIn("missing: pro-light-bravo.png", out)
        self.assertLessEqual(len(case.takes("pro-light-bravo.png")), 2, "a failing screenshot was tried again and again")

    def test_two_screens_with_one_picture_fail_the_run(self):
        case = Case("equal")
        code, out = case.run(FAKE_LOOKS=json.dumps({ALPHA_KEY: "same", BRAVO_KEY: "same"}))
        self.assertNotEqual(code, 0, "exit 0 with two screens in one picture:\n" + out)
        self.assertRegex(out, r"(?i)(alpha[^\n]*bravo|bravo[^\n]*alpha)")

    def test_a_picture_that_does_not_show_the_screen_fails_the_run(self):
        still, most = constant("STILL", 3), constant("RETAKES", 10)
        one = ("--pose", "pro", "--theme", "light", "--screen")
        for label, screen, fake, cause, count in (
            ("crashed", "alpha", {"FAKE_CRASH": ALPHA_KEY}, r"not running", 1),
            ("home", "alpha", {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "home"})}, r"home screen", still + most),
            # The home screen's own picture is taken until it holds still too.
            ("home-late", "bravo", {"FAKE_LOOKS": json.dumps({BRAVO_KEY: "home"}),
                                    "FAKE_TAKES": json.dumps({"|pro|light": ["moving", "home"]})},
             r"home screen", still + most),
            ("blank", "alpha", {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "blank"})}, r"blank picture", still + most),
            ("blank-alone", "bravo", {"FAKE_LOOKS": json.dumps({BRAVO_KEY: "blank"})}, r"blank picture", still + most),
            # A home screen that is blank, or never holds still, is nothing to compare with.
            ("home-blank", "alpha", {"FAKE_TAKES": json.dumps({"|pro|light": ["blank"]})},
             r"no home-screen picture", still),
            ("home-moving", "alpha", {"FAKE_TAKES": json.dumps({"|pro|light": ["h%d" % n for n in range(still + most)]})},
             r"no home-screen picture", still),
            ("unreadable", "alpha", {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "garbage"})}, r"unknown", 1),
            ("same", None, {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "same", BRAVO_KEY: "same"})}, r"same picture", still),
        ):
            with self.subTest(label):
                case = Case("picture-" + label)
                code, out = case.run(*(one + (screen,) if screen else one[:-1]), **fake)
                self.assertNotEqual(code, 0, "exit 0 with a %s picture:\n%s" % (label, out))
                self.assertRegex(out, "(?i)" + cause)
                for name in (screen,) if screen else ("alpha", "bravo"):
                    self.assertEqual(len(case.takes("pro-light-%s.png" % name)), count,
                                     "wrong number of takes of a %s picture:\n%s" % (label, out))
                if label == "home-late":
                    self.assertEqual(len(case.takes(".home.png")), 1 + still, "the home screen did not hold still")
        self.assertEqual((still, most), (3, 10), "three takes in a row hold still, and ten retakes at most")

    def test_a_picture_drawn_late_passes_and_names_its_tries(self):
        still = constant("STILL", 3)
        for label, looks in (("blank", ["blank", "blank", "app"]), ("home", ["home", "home", "app"]),
                             ("moving", ["one", "two", "app"]), ("still-twice", ["one", "one", "app"])):
            tries = 2 + still
            with self.subTest(label):
                case = Case("late-" + label)
                code, out = case.run("--pose", "pro", "--theme", "light",
                                     FAKE_TAKES=json.dumps({BRAVO_KEY + "|pro|light": looks}))
                self.assertEqual(code, 0, "a picture that was drawn late failed:\n" + out)
                self.assertEqual(len(case.takes("pro-light-bravo.png")), tries, "not taken until it held still:\n" + out)
                self.assertEqual(len(case.takes("pro-light-alpha.png")), still, out)
                self.assertRegex(out, r"pro-light-bravo\.png[^\n]*\b%d\b|\b%d\b[^\n]*pro-light-bravo\.png" % (tries, tries),
                                 "no line names the picture and its tries")
                self.assertNotIn("pro-light-alpha.png", out, "a picture drawn at once is named")
                self.assertIsNotNone(case.pictures(out), "the last line names no folder:\n" + out)
                self.assertEqual(sorted(os.listdir(case.folder)),
                                 ["plan.json", "pro-light-alpha.png", "pro-light-bravo.png"], "an extra file stays")

        # ios-adblock's set: after two late pictures, a third one that is drawn late has its retakes while the hold,
        # read on the synthetic clock, has the time.
        case = Case("late-third", screens=["s%d" % n for n in range(7)] + ["once%d" % n for n in range(9)])
        late = ["blank"] * constant("RETAKES", 10)
        looks = {"-screen %s|folded|light" % n: late + ["app-" + n] for n in ("s1", "s2")}  # two screens, two pictures
        looks["-screen s3|folded|light"] = ["blank"] * still + ["drawn"]
        code, out = case.run(FAKE_CLOCK="1", FAKE_TAKES=json.dumps(looks))
        with self.subTest("third-late"):
            self.assertEqual(code, 0, "a late picture had no time although the hold had it:\n" + out[-2000:])
            self.assertEqual(len(case.takes("folded-light-s3.png")), 2 * still, out[-2000:])

        # A busy Mac, at 12 s a screenshot: six pictures are drawn late and s2 never holds still. A picture's budget is its
        # time to its STILL-th take, so its retakes raise no estimate for the pictures to come, and no take is cut.
        names = ["s%d" % n for n in range(12)]
        case = Case("late-busy", screens=names)
        looks = {"-screen %s|pro|light" % n: ["blank", "blank", "app-" + n] if at < 6 else ["app-" + n]
                 for at, n in enumerate(names)}
        looks["-screen s2|pro|light"] = ["x%d" % n for n in range(20)]
        code, out = case.run("--pose", "pro", "--theme", "light", FAKE_CLOCK="12", FAKE_TAKES=json.dumps(looks))
        with self.subTest("retakes-raise-no-budget"):
            self.assertEqual(code, 0, "the retakes of earlier pictures cost a later one its takes:\n" + out[-2000:])
            self.assertEqual(len(case.takes("pro-light-s2.png")), still + constant("RETAKES", 10), out[-2000:])

    def test_a_picture_that_never_holds_still_is_kept_at_the_bound(self):
        takes = constant("STILL", 3) + constant("RETAKES", 10)
        case = Case("spinner")
        code, out = case.run("--pose", "pro", "--theme", "light", "--screen", "bravo", FAKE_TAKES=json.dumps(
            {BRAVO_KEY + "|pro|light": ["frame%d" % n for n in range(takes + 5)]}))
        self.assertEqual(code, 0, "a drawn picture that never held still failed:\n" + out)
        self.assertEqual(len(case.takes("pro-light-bravo.png")), takes, out)
        self.assertIn("pro-light-bravo.png: never held still in %d takes" % takes, out)
        self.assertEqual(len(case.pictures(out) or []), 1, "the picture was not kept:\n" + out)

        # The hold runs out before the same picture has all its takes: a screenshot takes 100 s of the synthetic clock.
        case = Case("spinner-cut")
        code, out = case.run("--pose", "pro", "--theme", "light", "--screen", "bravo", FAKE_CLOCK="100",
                             FAKE_TAKES=json.dumps({BRAVO_KEY + "|pro|light": ["frame%d" % n for n in range(takes)]}))
        self.assertLess(len(case.takes("pro-light-bravo.png")), takes, "the hold never ran short:\n" + out)
        self.assertNotEqual(code, 0, "a picture cut short by the hold passed:\n" + out)
        self.assertNotIn("pro-light-bravo.png: never held still", out, "cut takes are called never still")
        self.assertRegex(out, r"pro-light-bravo\.png[^\n]*\bhold\b|\bhold\b[^\n]*pro-light-bravo\.png",
                         "no line says that the hold cut this picture's takes")

    def assert_judged(self, name, look, is_blank):
        case = Case(name)
        code, out = case.run("--screen", "bravo", FAKE_LOOKS=json.dumps({BRAVO_KEY: look}))
        if is_blank:
            self.assertNotEqual(code, 0, "a flat picture passed:\n" + out)
            self.assertIn("blank picture", out)
        else:
            self.assertEqual(code, 0, "a picture with content failed:\n" + out)

    def test_content_above_the_top_quarter_line_is_not_blank(self):
        for label, parts, is_blank in (("content", ["marks", "top"], False), ("status-bar-only", ["marks"], True)):
            with self.subTest(label):
                self.assert_judged("top-" + label, {"parts": parts}, is_blank)

    def test_a_filtered_png_is_read_right(self):
        for kind, parts, is_blank in ((1, ["patch"], False), (1, [], True), (2, ["patch"], False), (2, [], True),
                                      (3, ["zeros"], False), (3, [], True), (4, ["patch"], False), (4, [], True)):
            with self.subTest(filter=kind, blank=is_blank):
                self.assert_judged("filter-%d-%s" % (kind, is_blank), {"filter": kind, "parts": parts}, is_blank)

    def test_an_interrupt_waits_for_the_cleanup_of_sim_test(self):
        for name in ("SIGINT", "SIGTERM"):
            with self.subTest(name):
                # A shell's background job ignores SIGINT, and a child would inherit that.
                number = getattr(signal, name)
                before = signal.signal(number, lambda *_: None)
                try:
                    case = Case("interrupt-" + name)
                    code, out = case.run(FAKE_INTERRUPT=name)
                finally:
                    signal.signal(number, before)
                self.assertEqual(case.read("cleaned"), "1", "the command exited before sim-test ended its cleanup:\n" + out)
                self.assertNotEqual(code, 0, out)

    def test_a_failed_restore_fails_the_run_and_names_the_state(self):
        for step, state in (("uninstall", r"install|\bapp\b"), ("status_bar", r"status.?bar"),
                            ("appearance", r"theme|appearance"), ("fold", r"fold|posture")):
            with self.subTest(step):
                case = Case("broken-" + step, angle="0.0" if step == "fold" else "180.0")
                code, out = case.run(FAKE_BROKEN_RESTORE=step)
                self.assertNotEqual(code, 0, "exit 0 with a failed restore:\n" + out)
                self.assertRegex(out, r"(?i)(restor|left|still)[^\n]*(%s)|(%s)[^\n]*(restor|left|still)" % (state, state))

    def test_a_screen_set_too_long_for_one_hold_stops_before_it_starts(self):
        case = Case("long-30", screens=["s%d" % n for n in range(30)])
        code, out = case.run()
        self.assertNotEqual(code, 0, "a run of 30 screens passed:\n" + out[-2000:])
        self.assertEqual([c for c in case.calls() if c[0] in ("sim-test", "xcrun", "duo-fold")], [], "it started anyway")
        self.assertEqual(case.read("build.log"), "", "a run of 30 screens ran the build")
        self.assertRegex(out, r"\b900 s\b", "the refusal does not name the limit")
        self.assertIn("--pose", out, "the refusal does not name --pose")

        # ios-adblock's set, 7 screens in each pose and theme and 9 taken once, gets as far as the build, which fails
        # here so that no picture is taken.
        case = Case("long-adblock", screens=["s%d" % n for n in range(7)] + ["once%d" % n for n in range(9)],
                    build='echo built >> "$FAKE_STATE/build.log"; exit 1')
        code, out = case.run()
        with self.subTest("ios-adblock"):
            self.assertEqual(case.read("build.log"), "built\n", "the screens of ios-adblock were refused:\n" + out)

        # 5 screens that stay blank on the Duo: the retakes of a device take only the time its hold has left, so every picture
        # is still taken and the device's run ends inside the hold. A screenshot takes 2 s of the synthetic clock.
        names = ["s%d" % n for n in range(5)]
        case = Case("long-blank", screens=names)
        blank = {"-screen %s|%s|%s" % (n, p, t): ["blank"]
                 for n in names for p in ("folded", "half", "open") for t in ("light", "dark")}
        code, out = case.run(FAKE_CLOCK="2", FAKE_TAKES=json.dumps(blank))
        self.assertNotEqual(code, 0, out[-2000:])
        still = constant("STILL", 3)
        self.assertGreaterEqual(len(case.takes("open-dark-s4.png")), still, "the last picture of the Duo was not taken")
        self.assertGreater(len(case.takes("folded-light-s0.png")), still,
                           "the first picture of the Duo was not retaken:\n" + out[-2000:])
        spent = float(case.read("clock")) - float(case.read("clock-start-duo"))
        self.assertLessEqual(spent, 900, "the retakes made the Duo's run outlast its hold")
        self.assertIn("blank picture: open-dark-s4.png", out)
        self.assert_left_as_found(case, "180.0", "light")

        # The hold also keeps the restore's reserve free: 74 Pro pictures and one home screen are estimated to fill the
        # rest of it exactly, and one picture more is refused.
        for count, admitted in ((74, True), (75, False)):
            case = Case("reserve-%d" % count, screens=["s%d" % n for n in range(count)],
                        build='echo built >> "$FAKE_STATE/build.log"; exit 1')
            code, out = case.run("--pose", "pro", "--theme", "light")
            with self.subTest("reserve", screens=count):
                self.assertEqual(case.read("build.log"), "built\n" if admitted else "", out[-2000:])

        # A busy Mac, at 30 s a screenshot: a set that fits runs to its end, and one that the estimate admits but the hold
        # cannot take is ended by the tool itself, inside the hold, with the count and the cause.
        for count, fits in ((5, True), (12, False)):
            with self.subTest("slow", screens=count):
                names = ["s%d" % n for n in range(count)]
                case = Case("slow-%d" % count, screens=names)
                # In the set that does not fit, one picture stays blank among drawn ones: the app draws, so the cause
                # is still the busy Mac.
                blank_one = {} if fits else {"-screen s0|pro|light": ["blank"]}
                code, out = case.run("--pose", "pro", "--theme", "light", FAKE_CLOCK="30",
                                     FAKE_TAKES=json.dumps(blank_one))
                taken = sum(1 for n in names if case.takes("pro-light-%s.png" % n))
                if fits:
                    self.assertEqual((code, taken), (0, count), "a set that fits did not run to its end:\n" + out)
                    continue
                spent = float(case.read("clock")) - float(case.read("clock-start-pro"))
                self.assertLessEqual(spent, 900, "the run outlasted its hold:\n" + out[-2000:])
                self.assertNotEqual(code, 0, out[-2000:])
                self.assertTrue(0 < taken < count, "took %d of %d pictures" % (taken, count))
                said = [line for line in out.splitlines() if re.search(r"\b%d of %d\b" % (taken, count), line)]
                self.assertTrue([line for line in said if re.search(r"\bhold\b", line)],
                                "no line says that the hold ran out after %d of %d pictures:\n%s" % (taken, count, out[-2000:]))
                self.assert_left_as_found(case, "180.0", "light")
                self.assertIn("no fault of the app", out)

        # An app that never draws uses up the hold too, and is at fault.
        names = ["s%d" % n for n in range(12)]
        case = Case("slow-blank", screens=names)
        code, out = case.run("--pose", "pro", "--theme", "light", FAKE_CLOCK="30", FAKE_TAKES=json.dumps(
            {"-screen %s|pro|light" % n: ["blank"] for n in names}))
        self.assertRegex(out, r"hold ran out after \d+ of 12 pictures")
        with self.subTest("never-draws"):
            self.assertNotIn("no fault of the app", out)

    def test_a_failure_in_the_middle_restores_what_was_found(self):
        # The failing picture is in another fold and theme than the ones found, so a restore to a fixed value shows.
        # A failed picture lets the run go on. A TERM ends it at once, so only a restore on every exit passes that row.
        retake = {"FAKE_TAKES": json.dumps({ALPHA_KEY + "|folded|dark": ["blank"]}), "FAKE_TERM_TAKE": "2"}
        for angle, theme, fail, how, more in (("180.0", "light", "folded|dark", "FAKE_FAIL_SHOT", {}),
                                              ("0.0", "dark", "open|light", "FAKE_FAIL_SHOT", {}),
                                              ("180.0", "light", "folded|dark", "FAKE_TERM_SHOT", {}),
                                              ("180.0", "light", "folded|dark", "FAKE_TERM_SHOT", retake)):
            with self.subTest(found=(angle, theme), how=how, retake=bool(more)):
                case = Case("restore-" + theme + how + str(len(more)), angle=angle, theme=theme)
                code, out = case.run(**{how: fail}, **more)
                self.assertEqual(case.read("failed"), fail, "the run never reached the failing picture:\n" + out)
                self.assertNotEqual(code, 0, out)
                self.assert_left_as_found(case, angle, theme)
                if how == "FAKE_TERM_SHOT" and not more:
                    self.assert_timed_after_restore(out)

        # An install that fails raises out of the run: the app the build left is a file.
        case = Case("restore-raise", build="mkdir -p build && touch build/Fixture.app")
        code, out = case.run("--pose", "pro", "--theme", "light")
        self.assertIn("the install of", out)
        with self.subTest("raise"):
            self.assert_timed_after_restore(out)

    def assert_timed_after_restore(self, out):
        self.assertIn("restore took", out)
        # The last restore is that of the device whose run stopped.
        self.assertIn("timed:", out[out.rindex("restore took"):], "no `timed:` line after the stopped run's restore")


if __name__ == "__main__":
    unittest.main()
