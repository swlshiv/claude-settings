#!/usr/bin/env python3
"""Tests for actions/sim-boot, which boots the phone simulators a job needs on a GitHub Mac. No case boots a real one.

A case runs the `run:` steps of action.yml as a runner does: each step's `env:` with its expressions filled in, under
`bash -eo pipefail`, with GITHUB_ENV and GITHUB_PATH carried to the next step. So the name and the language of the script
beside action.yml are free. `xcrun`, `xcodebuild` and `uname` are fakes first on PATH, and HOME is a folder of the case.
The action reads the host from `uname -s` or RUNNER_OS: a case sets both.

Run: python3 actions/sim-boot/test_sim_boot.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run

RUN = _test_temp.run_folder()
TOOLS = ("sim-test", "screen-check", "duo-fold", "compile-queue", "native-check-post")

DUO_TYPE = "com.apple.CoreSimulator.SimDeviceType.iPhone-Duo"
PRO_TYPE = "com.apple.CoreSimulator.SimDeviceType.iPhone-18-Pro"
TYPES = {"duo": ("iPhone Duo", DUO_TYPE), "pro": ("iPhone 18 Pro", PRO_TYPE)}
# Longer names come first, so a match by substring takes the wrong type.
DEVICE_TYPES = [{"name": n, "identifier": "com.apple.CoreSimulator.SimDeviceType." + n.replace(" ", "-")}
                for n in ("iPhone Duo Lite", "iPhone 18 Pro Max", "iPhone Duo", "iPhone 18 Pro")]


def runtime(version, types=(DUO_TYPE, PRO_TYPE), available=True, platform="iOS"):
    return {"identifier": "com.apple.CoreSimulator.SimRuntime.%s-%s" % (platform, version.replace(".", "-")),
            "name": "%s %s" % (platform, version), "version": version, "isAvailable": available,
            "supportedDeviceTypes": [{"identifier": t} for t in types]}


# The one to pick is 27.10: newer than 27.9 as numbers, not as text.
BEST = "com.apple.CoreSimulator.SimRuntime.iOS-27-10"
RUNTIMES = [
    runtime("27.9"),
    runtime("28.0", available=False),
    runtime("27.10"),
    runtime("29.0", types=("com.apple.CoreSimulator.SimDeviceType.iPhone-Other",)),  # a runtime tied to one other device
    runtime("30.0", platform="watchOS"),
    runtime("26.4"),
]

XCRUN = r'''
import json, os, sys
state = os.environ["FAKE_STATE"]
args = sys.argv[1:]

def load(key):
    with open(os.path.join(state, key)) as f:
        return json.load(f)

def save(devices):
    with open(os.path.join(state, "devices.json"), "w") as f:
        json.dump(devices, f)

with open(os.path.join(state, "xcrun.log"), "a") as f:
    f.write(json.dumps(args) + "\n")
if args[:1] != ["simctl"]:
    sys.exit("fake xcrun: only simctl")
verb, rest = args[1], args[2:]
as_json = "-j" in rest or "--json" in rest
rest = [a for a in rest if a not in ("-j", "--json")]
if os.environ.get("FAKE_FAIL") == verb:
    sys.exit("fake xcrun: simctl refused")
devices = load("devices.json")

def find(ref):
    for d in devices:
        if ref in (d["udid"], d["name"]):
            return d
    sys.exit("fake xcrun: no device " + ref)

if verb == "list":
    what = rest[0] if rest else ""
    if what == "devicetypes":
        types = load("devicetypes.json")
        print(json.dumps({"devicetypes": types}) if as_json else
              "\n".join("%s (%s)" % (t["name"], t["identifier"]) for t in types))
    elif what == "runtimes":
        found = load("runtimes.json")
        if "available" in rest:
            found = [r for r in found if r["isAvailable"]]
        print(json.dumps({"runtimes": found}) if as_json else
              "\n".join("%s - %s" % (r["name"], r["identifier"]) for r in found))
    elif what == "devices":
        shown = [d for d in devices if "booted" not in rest or d["state"] == "Booted"]
        if as_json:
            grouped = {}
            for d in shown:
                grouped.setdefault(d["runtime"], []).append(dict(d, isAvailable=True, deviceTypeIdentifier=d["type"]))
            print(json.dumps({"devices": grouped}))
        else:
            for d in shown:
                print("    %s (%s) (%s)" % (d["name"], d["udid"], d["state"]))
    else:
        sys.exit("fake xcrun: list " + what)
elif verb == "create":
    name, kind, run = rest
    udid = "5E7AC1C1-0000-4000-8000-%012d" % (len(devices) + 1)
    devices.append({"udid": udid, "name": name, "type": kind, "runtime": run, "state": "Shutdown"})
    save(devices)
    print(udid)
elif verb in ("boot", "bootstatus", "shutdown"):
    d = find(rest[0])
    if verb == "boot" and d["state"] == "Booted":
        sys.exit("fake xcrun: already booted")
    if verb == "boot" or (verb == "bootstatus" and "-b" in rest):
        d["state"] = "Booted"
    elif verb == "shutdown":
        d["state"] = "Shutdown"
    save(devices)
elif verb == "spawn":
    if "read" in rest:
        print("0")
elif verb == "ui":
    if rest[1:] == ["content_size"]:
        print("large")
'''

XCODEBUILD = r'''
import json, os, sys
with open(os.path.join(os.environ["FAKE_STATE"], "xcodebuild.log"), "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
sys.exit(int(os.environ.get("FAKE_XC_RC", "0")))
'''


def steps_of(text):
    """[(env, script)] for each `run:` step of one composite action.yml."""
    out, inside, blocks = [], False, []
    for line in text.splitlines():
        if line.rstrip() == "  steps:":
            inside = True
        elif inside and line.startswith("    - "):
            blocks.append(["      " + line[6:]])
        elif inside and blocks:
            blocks[-1].append(line)
    for block in blocks:
        env, script, key = {}, [], None
        for line in block:
            top = re.match(r"      ([\w-]+):\s*(.*)$", line)
            if top:
                key = top[1]
                if key == "run" and not re.match(r"[|>]", top[2]):
                    script = [top[2]]
            elif key == "run" and (not line.strip() or line.startswith("        ")):
                script.append(line[8:])
            elif key == "env":
                pair = re.match(r"        (\w+):\s*(.*?)\s*$", line)
                if pair:
                    env[pair[1]] = pair[2].strip("\"'")
        if script:
            out.append((env, "\n".join(script) + "\n"))
    return out


class Runner:
    """A fake GitHub Mac runner: its own HOME, its fakes, and the files a step writes to."""

    def __init__(self, name, runtimes=None, types=None, **env):
        self.dir = os.path.join(RUN, name)
        shutil.rmtree(self.dir, ignore_errors=True)
        self.home = os.path.join(self.dir, "home")
        self.state = os.path.join(self.dir, "state")
        self.bin = os.path.join(self.dir, "bin")
        self.project = os.path.join(self.dir, "project")
        for d in (self.home, self.state, self.bin, self.project, os.path.join(self.dir, "temp")):
            os.makedirs(d)
        self._write_state("devicetypes.json", DEVICE_TYPES if types is None else types)
        self._write_state("runtimes.json", RUNTIMES if runtimes is None else runtimes)
        self._write_state("devices.json", [])
        python = "#!%s\n" % sys.executable
        self._fake("xcrun", python + XCRUN)
        self._fake("xcodebuild", python + XCODEBUILD)
        self._fake("uname", '#!/bin/sh\nif [ "${1:-}" = -m ]; then echo arm64; else echo "$FAKE_UNAME"; fi\n')
        self._fake("python3", '#!/bin/sh\nexec "%s" "$@"\n' % sys.executable)
        self.env = {"PATH": os.pathsep.join([self.bin, "/usr/bin", "/bin"]), "HOME": self.home, "FAKE_STATE": self.state,
                    "FAKE_UNAME": "Darwin", "RUNNER_OS": "macOS", "RUNNER_TEMP": os.path.join(self.dir, "temp"),
                    "TMPDIR": os.path.join(self.dir, "temp"), "CI": "true", "GITHUB_ACTIONS": "true"}
        for key, value in env.items():
            if value is None:
                self.env.pop(key, None)
            else:
                self.env[key] = value
        self.exported = {}  # what the action wrote to GITHUB_ENV
        self.added_path = []  # what it wrote to GITHUB_PATH

    def _write_state(self, name, value):
        with open(os.path.join(self.state, name), "w") as f:
            json.dump(value, f)

    def _fake(self, name, text):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def job_env(self):
        """The environment of a later step of the job."""
        env = dict(self.env, **self.exported)
        env["PATH"] = os.pathsep.join(self.added_path + [env["PATH"]])
        return env

    def run(self, argv, env=None):
        code, out, stopped = _nowindow.run_until_hang(
            argv, cwd=self.project, env=env or self.job_env(), stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        assert not stopped, "%s hung: %s\n%s" % (argv[0], stopped, out)
        return code, out

    def sim_boot(self, devices):
        """(exit code, output) of the action's steps with this `devices` input. 127 with no action.yml to run."""
        try:
            with open(os.path.join(HERE, "action.yml"), encoding="utf-8") as f:
                steps = steps_of(f.read())
        except FileNotFoundError:
            return 127, ""
        values = {"inputs.devices": devices, "github.action_path": HERE, "runner.temp": self.env["RUNNER_TEMP"]}

        def fill(text):
            def one(found):
                assert found[1] in values, "the harness fills no ${{ %s }}" % found[1]
                return values[found[1]]
            return re.sub(r"\$\{\{\s*(.*?)\s*\}\}", one, text)

        out = ""
        for number, (step_env, script) in enumerate(steps):
            files = {key: os.path.join(self.dir, "%s.%d" % (key, number)) for key in ("GITHUB_ENV", "GITHUB_PATH")}
            for path in files.values():
                open(path, "w").close()
            path = os.path.join(self.dir, "step.%d.sh" % number)
            with open(path, "w") as f:
                f.write(fill(script))
            env = dict(self.job_env(), GITHUB_ACTION_PATH=HERE, **files)
            env.update({k: fill(v) for k, v in step_env.items()})
            code, said = self.run(["bash", "-eo", "pipefail", path], env)
            out += said
            with open(files["GITHUB_ENV"]) as f:
                self.exported.update(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
            with open(files["GITHUB_PATH"]) as f:
                for line in f.read().splitlines():
                    self.added_path.insert(0, line)
            if code:
                return code, out
        return 0, out

    def log(self, name):
        try:
            with open(os.path.join(self.state, name)) as f:
                return [json.loads(line) for line in f]
        except FileNotFoundError:
            return []

    def simctl(self):
        return [c[1:] for c in self.log("xcrun.log")]

    def devices(self):
        with open(os.path.join(self.state, "devices.json")) as f:
            return json.load(f)


class SimBoot(unittest.TestCase):
    def assert_booted(self, runner, out, words, run=BEST):
        booted = {d["type"]: d for d in runner.devices() if d["state"] == "Booted"}
        self.assertEqual(sorted(d["type"] for d in runner.devices()), sorted(TYPES[w][1] for w in words),
                         "not one device of each asked type:\n" + out)
        self.assertEqual(sorted(booted), sorted(TYPES[w][1] for w in words), "not each device is booted:\n" + out)
        for word in words:
            name, kind = TYPES[word]
            device = booted[kind]
            self.assertEqual(device["runtime"], run, "not the newest available iOS runtime that lists " + name)
            self.assertIn(name, device["name"], "sim-test finds the role by this name")
            self.assertTrue(any(c[0] == "bootstatus" and device["udid"] in c and "-b" in c for c in runner.simctl()),
                            "no bootstatus -b for " + name)
        self.assertEqual({k: v for k, v in runner.exported.items() if k.startswith("SIM_UDID")},
                         {"SIM_UDID_" + w.upper(): booted[TYPES[w][1]]["udid"] for w in words})

    def test_each_asked_device_is_created_booted_and_exported(self):
        for devices in ("duo", "pro", "duo pro", "pro duo"):
            with self.subTest(devices=devices):
                runner = Runner("boot-" + devices.replace(" ", "-"))
                code, out = runner.sim_boot(devices)
                self.assertEqual(code, 0, out)
                self.assert_booted(runner, out, devices.split())

    def test_a_word_other_than_duo_or_pro_fails_before_any_simctl_call(self):
        for number, devices in enumerate(("", "  ", "ipad", "duo ipad", "Duo", "iPhone Duo")):
            with self.subTest(devices=devices):
                runner = Runner("words-%d" % number)
                code, out = runner.sim_boot(devices)
                self.assertNotIn(code, (0, 127), "the action did not refuse %r:\n%s" % (devices, out))
                self.assertRegex(out, r"\bduo\b", "the message names no allowed word")
                self.assertRegex(out, r"\bpro\b", "the message names no allowed word")
                self.assertEqual(runner.simctl(), [])

    def test_outside_github_actions_it_refuses_and_boots_nothing(self):
        for number, value in enumerate((None, "", "false")):
            with self.subTest(GITHUB_ACTIONS=value):
                runner = Runner("outside-%d" % number, GITHUB_ACTIONS=value)
                code, out = runner.sim_boot("duo pro")
                self.assertNotIn(code, (0, 127), "the action did not refuse:\n" + out)
                self.assertRegex(out, r"GitHub Actions|GITHUB_ACTIONS")
                self.assertEqual(runner.simctl(), [])

    def test_a_host_that_is_not_macos_fails_with_one_plain_line(self):
        runner = Runner("linux", FAKE_UNAME="Linux", RUNNER_OS="Linux")
        code, out = runner.sim_boot("duo")
        self.assertNotIn(code, (0, 127), "the action did not fail:\n" + out)
        lines = [line for line in out.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "not one line:\n" + out)
        self.assertRegex(lines[0], r"(?i)mac")
        self.assertEqual(runner.simctl(), [])

    def test_a_missing_device_type_is_named_and_nothing_is_created(self):
        runner = Runner("no-type", types=[t for t in DEVICE_TYPES if t["name"] != "iPhone Duo"])
        code, out = runner.sim_boot("duo")
        self.assertNotIn(code, (0, 127), "the action did not fail:\n" + out)
        self.assertIn("iPhone Duo", out)
        self.assertEqual(runner.devices(), [])

    def test_no_runtime_for_the_type_is_named_and_nothing_is_created(self):
        runner = Runner("no-runtime", runtimes=[runtime("27.0", types=(DUO_TYPE,)), runtime("28.0", available=False)])
        code, out = runner.sim_boot("pro")
        self.assertNotIn(code, (0, 127), "the action did not fail:\n" + out)
        self.assertRegex(out, r"(?i)runtime")
        self.assertRegex(out, r"iPhone[ -]18[ -]Pro")
        self.assertEqual(runner.devices(), [])

    def test_a_failed_simctl_step_fails_the_action_and_is_named(self):
        later = {"create": ("boot", "bootstatus"), "boot": ("bootstatus",), "bootstatus": ()}
        for verb, after in later.items():
            with self.subTest(verb=verb):
                runner = Runner("fail-" + verb, FAKE_FAIL=verb)
                code, out = runner.sim_boot("duo")
                self.assertNotIn(code, (0, 127), "the action did not fail:\n" + out)
                # bootstatus -b alone also boots, so a script with no `boot` call meets no failing `boot`.
                self.assertRegex(out.replace("sim-boot", ""), r"\b%s\b" % verb, "the failed call is not named:\n" + out)
                self.assertEqual([c[0] for c in runner.simctl() if c[0] in after], [], "it went on after the failure")
                self.assertNotIn("SIM_UDID_DUO", runner.exported)

    def test_the_tools_are_found_on_path_and_in_the_claude_bin_folder(self):
        runner = Runner("tools")
        code, out = runner.sim_boot("duo")
        self.assertEqual(code, 0, out)
        added = os.pathsep.join(runner.added_path)
        for tool in TOOLS:
            home = os.path.join(runner.home, ".claude", "bin", tool)
            for how, found in (("GITHUB_PATH", shutil.which(tool, path=added or os.devnull)), ("~/.claude/bin", home)):
                with self.subTest(tool=tool, by=how):
                    self.assertTrue(found and os.access(found, os.X_OK), "%s is not found by %s" % (tool, how))

    def test_a_file_already_in_the_claude_bin_folder_is_never_replaced(self):
        runner = Runner("keep")
        folder = os.path.join(runner.home, ".claude", "bin")
        os.makedirs(folder)
        mine = os.path.join(folder, "sim-test")
        with open(mine, "w") as f:
            f.write("mine\n")
        code, out = runner.sim_boot("duo")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.islink(mine), "the file was replaced")
        with open(mine) as f:
            self.assertEqual(f.read(), "mine\n")
        for tool in TOOLS[1:]:
            self.assertTrue(os.access(os.path.join(folder, tool), os.X_OK), tool + " was not added beside it")


class SimTestOnTheRunner(unittest.TestCase):
    """bin/sim-test, the real one, on the runner the action left."""

    ARGS = ["-scheme", "App", "-only-testing:AppUITests/Two Words"]

    def assert_uses(self, runner, argv, udid):
        before = len(runner.simctl())
        code, out = runner.run(argv + self.ARGS)
        self.assertEqual(code, 0, out)
        self.assertEqual(runner.log("xcodebuild.log")[-1],
                         ["test"] + self.ARGS + ["-collect-test-diagnostics", "never",
                                                 "-destination", "platform=iOS Simulator,id=" + udid], out)
        self.assert_left_alone(runner, before, out)

    def assert_left_alone(self, runner, before, out):
        verbs = [c[0] for c in runner.simctl()[before:]]
        self.assertEqual([v for v in verbs if v in ("create", "boot", "shutdown", "erase", "delete")], [], out)
        state = os.path.join(runner.home, ".claude", "state")
        self.assertFalse(os.path.exists(os.path.join(state, "sim-lease")), "a lease was written")
        self.assertEqual([n for n in os.listdir(state) if n.startswith("sim-test.")], [], "a lock was left")

    def assert_hold(self, runner, argv):
        before = len(runner.simctl())
        code, out = runner.run(argv + ["--hold", "--", "true"])
        self.assertEqual(code, 0, out)
        self.assert_left_alone(runner, before, out)

    def test_after_sim_boot_sim_test_uses_the_booted_device_by_path_and_by_the_claude_bin_folder(self):
        for devices in ("duo", "duo pro"):
            with self.subTest(devices=devices):
                runner = Runner("e2e-" + devices.replace(" ", "-"))
                code, out = runner.sim_boot(devices)
                self.assertEqual(code, 0, out)
                for tool in ("sim-test", os.path.join(runner.home, ".claude", "bin", "sim-test")):
                    for word in devices.split():
                        role = [] if word == "duo" else ["--device", word]
                        self.assert_uses(runner, [tool] + role, runner.exported["SIM_UDID_" + word.upper()])
                        self.assert_hold(runner, [tool] + role)

    def test_sim_test_uses_a_device_already_booted_on_a_runner(self):
        # The control of the case above, with no action: the fake and bin/sim-test agree, and nothing in it waits on a runner.
        runner = Runner("control")
        booted = [{"udid": "5E7AC1C1-0000-4000-8000-%012d" % n, "name": "ci " + TYPES[w][0], "type": TYPES[w][1],
                   "runtime": BEST, "state": "Booted"} for n, w in enumerate(("duo", "pro"), 1)]
        runner._write_state("devices.json", booted)
        tool = os.path.join(ROOT, "bin", "sim-test")
        for device, role in zip(booted, ([], ["--device", "pro"])):
            self.assert_uses(runner, [tool] + role, device["udid"])
            self.assert_hold(runner, [tool] + role)


if __name__ == "__main__":
    unittest.main()
