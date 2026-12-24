#!/usr/bin/env python3
"""Tests for bin/screen-check, the shared iPhone screen check. No case boots a simulator.

The command runs as a copy inside the case folder, with fakes beside it and first on PATH: sim-test, duo-fold, hinge, xcrun,
compile-queue and sleep. A command that looks for a sibling tool in its own folder therefore finds the fake too. Each fake
keeps the simulator's state in files and logs its call. A fake picture holds only the screen's look, never the pose or the
theme, so a passing run also shows that poses and themes are never compared with each other.

The contract: `screen-check [--list] [--screen NAME] [--pose P] [--theme T]` in a repo with .claude/screens-ios.json. Exit 0 only when
every picture is there. The last line of a run names the picture folder.
"""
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

def png(look):
    """A real 4x4 RGB png: two colours taken from the look, or one colour for the look "blank"."""
    digest = hashlib.sha256(look.encode()).digest()
    first, second = digest[:3], digest[:3] if look == "blank" else digest[3:6]
    rows = b"".join(b"\x00" + (first if y < 2 else second) * 4 for y in range(4))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))

def broken(what):
    """True when `what` is the restore step this case breaks, and the last picture of the run has been taken."""
    return os.environ.get("FAKE_BROKEN_RESTORE") == what and get("taken-open|dark") == "1"

def shoot(udid, target, display=""):
    now = [pose(udid), get("theme-" + udid)]
    screen = get("screen-" + udid)
    if now == os.environ.get("FAKE_TERM_SHOT", "").split("|"):
        put("failed", "|".join(now))
        os.kill(os.getppid(), signal.SIGTERM)  # what sim-test does when the hold ends
        sys.exit(1)
    if now == os.environ.get("FAKE_FAIL_SHOT", "").split("|"):
        put("failed", "|".join(now))
        sys.exit(1)
    if [screen] + now == os.environ.get("FAKE_SKIP_SHOT", "").split("|"):
        put("skipped", "|".join([screen] + now))
        sys.exit(0)
    put("taken-" + "|".join(now), "1")
    look = json.loads(os.environ.get("FAKE_LOOKS", "{}")).get(screen, screen or "home")
    if display == "--display=LCD" and os.environ.get("FAKE_STALE_OUTER"):
        look = "stale"  # the outer screen never updates
    with open(target, "wb") as f:
        f.write(b"not a png " + screen.encode() if look == "garbage" else png(look))

if name == "sleep":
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
        elif broken("appearance") and rest[2] == "light":
            sys.exit(1)
        else:
            put("theme-" + rest[0], rest[2])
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


class Case:
    """One case folder: the fake simulator's state, the fakes, a copy of the command, and a repo with two screens."""

    def __init__(self, name, angle="180.0", theme="light", screens=()):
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
        config = {
            "build": 'mkdir -p build/Fixture.app && echo "queued=$FAKE_IN_QUEUE" >> "$FAKE_STATE/build.log"',
            "app": "build/Fixture.app",
            "bundle": BUNDLE,
            "screens": [
                {"name": "alpha", "args": ["-screen", "alpha"]},
                {"name": "bravo", "link": BRAVO_KEY, "once": True},
            ] + [{"name": n, "args": ["-screen", n]} for n in screens],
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
        code, out, stopped = _nowindow.run_until_hang(
            [self.command, *args], cwd=self.repo, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        assert not stopped, "screen-check hung: %s\n%s" % (stopped, out)
        return code, out

    def pictures(self, out):
        """The pngs under the folder the last line names, or None when that line names no folder."""
        last = (out.strip().splitlines() or [""])[-1]
        for found in re.finditer(r"/.*", last):
            folder = found.group(0).rstrip(" .:'\")")
            if os.path.isdir(folder):
                self.folder = folder
                return [os.path.join(d, n) for d, _, names in os.walk(folder) for n in names if n.endswith(".png")]
        return None


class ScreenCheck(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(TOOL), "no command at bin/screen-check")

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

    def test_a_missing_picture_fails_the_run_and_names_the_screen(self):
        case = Case("missing")
        code, out = case.run(FAKE_SKIP_SHOT="%s|half|dark" % ALPHA_KEY)
        self.assertEqual(case.read("skipped"), "%s|half|dark" % ALPHA_KEY, "the run never reached the missing picture:\n" + out)
        self.assertNotEqual(code, 0, "exit 0 with a picture missing:\n" + out)
        self.assertRegex(out, r"(?i)(fail|miss|no picture)[^\n]*alpha|alpha[^\n]*(fail|miss|no picture)")

    def test_two_screens_with_one_picture_fail_the_run(self):
        case = Case("equal")
        code, out = case.run(FAKE_LOOKS=json.dumps({ALPHA_KEY: "same", BRAVO_KEY: "same"}))
        self.assertNotEqual(code, 0, "exit 0 with two screens in one picture:\n" + out)
        self.assertRegex(out, r"(?i)(alpha[^\n]*bravo|bravo[^\n]*alpha)")

    def test_a_picture_that_does_not_show_the_screen_fails_the_run(self):
        for label, args, fake, cause in (
            ("crashed", ("--screen", "alpha"), {"FAKE_CRASH": ALPHA_KEY}, r"not running"),
            ("home", ("--screen", "alpha"), {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "home"})}, r"home screen"),
            ("blank", ("--screen", "alpha"), {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "blank"})}, r"blank|one colou?r"),
            ("blank-alone", ("--screen", "bravo"), {"FAKE_LOOKS": json.dumps({BRAVO_KEY: "blank"})}, r"blank|one colou?r"),
            ("unreadable", ("--screen", "alpha"), {"FAKE_LOOKS": json.dumps({ALPHA_KEY: "garbage"})}, r"unknown"),
        ):
            with self.subTest(label):
                case = Case("picture-" + label)
                code, out = case.run(*args, **fake)
                self.assertNotEqual(code, 0, "exit 0 with a %s picture:\n%s" % (label, out))
                self.assertRegex(out, "(?i)" + cause)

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
        case = Case("long", screens=["s%03d" % n for n in range(200)])
        code, out = case.run()
        self.assertNotEqual(code, 0, "a run that cannot end inside the hold passed:\n" + out[-2000:])
        self.assertEqual([c for c in case.calls() if c[0] in ("sim-test", "xcrun", "duo-fold")], [], "it started anyway")
        self.assertRegex(out, r"(?i)900|\bhold\b")

    def test_a_failure_in_the_middle_restores_what_was_found(self):
        # The failing picture is in another fold and theme than the ones found, so a restore to a fixed value shows.
        # A failed picture lets the run go on. A TERM ends it at once, so only a restore on every exit passes that row.
        for angle, theme, fail, how in (("180.0", "light", "folded|dark", "FAKE_FAIL_SHOT"),
                                        ("0.0", "dark", "open|light", "FAKE_FAIL_SHOT"),
                                        ("180.0", "light", "folded|dark", "FAKE_TERM_SHOT")):
            with self.subTest(found=(angle, theme), how=how):
                case = Case("restore-" + theme + how, angle=angle, theme=theme)
                code, out = case.run(**{how: fail})
                self.assertEqual(case.read("failed"), fail, "the run never reached the failing picture:\n" + out)
                self.assertNotEqual(code, 0, out)
                self.assert_left_as_found(case, angle, theme)


if __name__ == "__main__":
    unittest.main()
