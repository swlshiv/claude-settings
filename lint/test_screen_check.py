#!/usr/bin/env python3
"""Tests for bin/screen-check, the shared iPhone screen check. No case boots a simulator.

The command runs as a copy inside the case folder, with fakes beside it and first on PATH: sim-test, duo-fold, hinge, xcrun,
compile-queue and sleep. A command that looks for a sibling tool in its own folder therefore finds the fake too. Each fake
keeps the simulator's state in files and logs its call. A fake picture holds only the screen's look, never the pose or the
theme, so a passing run also shows that poses and themes are never compared with each other.

The contract: `screen-check [--list] [--screen NAME] [--theme T]` in a repo with .claude/screens-ios.json. Exit 0 only when
every picture is there. The last line of a run names the picture folder.
"""
import json
import os
import re
import shutil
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
import json, os, sys, time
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

def shoot(udid, target):
    now = [pose(udid), get("theme-" + udid)]
    screen = get("screen-" + udid)
    if now == os.environ.get("FAKE_FAIL_SHOT", "").split("|"):
        put("failed", "|".join(now))
        sys.exit(1)
    if [screen] + now == os.environ.get("FAKE_SKIP_SHOT", "").split("|"):
        put("skipped", "|".join([screen] + now))
        sys.exit(0)
    look = json.loads(os.environ.get("FAKE_LOOKS", "{}")).get(screen, screen)
    with open(target, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + look.encode())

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
    if "--" in args:
        cmd = args[args.index("--") + 1:]
        os.execvp(cmd[0], cmd)
    print("sim-test: holding UDID-%s as pid %d for 300s" % (role, os.getpid()), flush=True)
    time.sleep(60)
elif name == "duo-fold":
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
        put("screen-" + udid, " ".join(rest[at + 2:]))
    elif cmd == "openurl":
        put("screen-" + rest[0], rest[1])
    elif cmd == "install":
        if not os.path.isdir(rest[1]):
            sys.exit(1)
        put("installed-" + rest[0], "1")
    elif cmd == "uninstall":
        put("installed-" + rest[0], "")
    elif cmd == "ui" and rest[1] == "appearance":
        if len(rest) == 2:
            print(get("theme-" + rest[0]))
        else:
            put("theme-" + rest[0], rest[2])
    elif cmd == "status_bar":
        put("statusbar-" + rest[0], "1" if rest[1] == "override" else "")
    elif cmd == "io":
        shoot(rest[0], rest[-1])
    elif cmd == "list":
        print(json.dumps({"devices": {}}) if "-j" in rest or "--json" in rest else
              "== Devices ==\n    iPhone Duo (UDID-duo) (Booted)\n    iPhone 18 Pro (UDID-pro) (Booted)")
'''
FAKES = ("sim-test", "duo-fold", "hinge", "xcrun", "compile-queue", "sleep")


class Case:
    """One case folder: the fake simulator's state, the fakes, a copy of the command, and a repo with two screens."""

    def __init__(self, name, angle="180.0", theme="light"):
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
            ],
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
                   HINGE=os.path.join(self.bin, "hinge"))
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
        ):
            with self.subTest(args=args):
                case = Case("list" + "".join(args))
                code, out = case.run("--list", *args)
                self.assertEqual(code, 0, out)
                lines = [line for line in out.splitlines() if "alpha" in line or "bravo" in line]
                self.assertEqual(sum("alpha" in line for line in lines), alpha, "wrong number of alpha pictures:\n" + out)
                self.assertEqual(sum("bravo" in line for line in lines), bravo, "wrong number of pictures of the once screen:\n" + out)
                self.assertEqual(len(set(lines)), alpha + bravo, "two pictures share one line:\n" + out)
                if themes:
                    self.assertFalse([line for line in lines if "light" in line], "the theme filter let light through")
                self.assertEqual(case.calls(), [], "--list started a tool")
                self.assertEqual(case.read("build.log"), "", "--list ran the build")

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

    def test_a_failure_in_the_middle_restores_what_was_found(self):
        # The failing picture is in another fold and theme than the ones found, so a restore to a fixed value shows.
        for angle, theme, fail in (("180.0", "light", "folded|dark"), ("0.0", "dark", "open|light")):
            with self.subTest(found=(angle, theme)):
                case = Case("restore-" + theme, angle=angle, theme=theme)
                code, out = case.run(FAKE_FAIL_SHOT=fail)
                self.assertEqual(case.read("failed"), fail, "the run never reached the failing picture:\n" + out)
                self.assertNotEqual(code, 0, out)
                self.assert_left_as_found(case, angle, theme)


if __name__ == "__main__":
    unittest.main()
