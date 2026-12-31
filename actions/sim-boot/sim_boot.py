#!/usr/bin/env python3
"""The step of actions/sim-boot: make and boot each asked phone simulator on a GitHub Mac, and put the shared tools
where a Makefile finds them. Env: DEVICES (words from duo and pro). bin/sim-test then reuses the booted device of
its role with no lease, so it needs no change here. A hung simctl call is ended by the step's shell, bin/hang-shell.

Cost per run: three simctl reads, then a create, a boot and a bootstatus per device; one link per tool."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402
import utf8_streams  # noqa: E402

TYPES = {"duo": "iPhone Duo", "pro": "iPhone 18 Pro"}
TOOLS = ("sim-test", "screen-check", "duo-fold", "compile-queue", "native-check-post")


def fail(why):
    print("sim-boot: " + why, flush=True)
    sys.exit(1)


def simctl(*args, capture=True):
    """What `xcrun simctl ARGS` printed on stdout, or "" when its output goes to the job log. A failure ends the step."""
    sys.stdout.flush()
    done = _nowindow.run(["xcrun", "simctl"] + list(args), stdin=_nowindow.subprocess.DEVNULL,
                         stdout=_nowindow.subprocess.PIPE if capture else None, text=True)
    if done.returncode:
        fail("`simctl %s` failed with exit code %d" % (" ".join(args), done.returncode))
    return (done.stdout or "").strip()


def version(runtime):
    return tuple(int(part) for part in runtime["version"].split(".") if part.isdigit())


def runtime_for(type_id, runtimes):
    """The newest available iOS runtime that lists this device type, or None."""
    fit = [r for r in runtimes
           if ".SimRuntime.iOS-" in r["identifier"] and r.get("isAvailable")
           and any(t.get("identifier") == type_id for t in r.get("supportedDeviceTypes", []))]
    return max(fit, key=version)["identifier"] if fit else None


def link_tools():
    """The repo's bin/ on the job's PATH, and each tool at ~/.claude/bin/, where no file is there yet."""
    source = os.path.join(ROOT, "bin")
    with open(os.environ["GITHUB_PATH"], "a", encoding="utf-8") as fh:
        fh.write(source + "\n")
    folder = os.path.join(os.path.expanduser("~"), ".claude", "bin")
    os.makedirs(folder, exist_ok=True)
    for name in TOOLS:
        link = os.path.join(folder, name)
        if not os.path.lexists(link):
            os.symlink(os.path.join(source, name), link)


def main():
    utf8_streams.force_utf8_streams()
    words = os.environ.get("DEVICES", "").split()
    if not words or set(words) - set(TYPES):
        fail("devices takes duo, pro, or both, not %r" % os.environ.get("DEVICES", ""))
    if os.environ.get("GITHUB_ACTIONS") != "true":
        fail("this runs in GitHub Actions only. On your own Mac, boot a simulator through sim-test.")
    if os.environ.get("RUNNER_OS") != "macOS":
        fail("a phone simulator needs a macOS runner")
    types = json.loads(simctl("list", "devicetypes", "-j"))["devicetypes"]
    runtimes = json.loads(simctl("list", "runtimes", "-j"))["runtimes"]
    plan = {}
    for word in words:  # every device is looked up before the first one is made
        name = TYPES[word]
        type_id = next((t["identifier"] for t in types if t["name"] == name), None)
        if not type_id:
            fail("this image has no device type named %s" % name)
        runtime = runtime_for(type_id, runtimes)
        if not runtime:
            fail("this image has no available iOS runtime that lists %s" % name)
        plan[word] = (name, type_id, runtime)
    udids = {}
    for word, (name, type_id, runtime) in plan.items():
        udid = simctl("create", "ci " + name, type_id, runtime)  # bin/sim-test finds the role by the name
        print("sim-boot: %s is %s on %s" % (name, udid, runtime))
        simctl("boot", udid, capture=False)
        simctl("bootstatus", udid, "-b", capture=False)
        udids[word] = udid
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as fh:
        fh.write("".join("SIM_UDID_%s=%s\n" % (word.upper(), udid) for word, udid in udids.items()))
    link_tools()


if __name__ == "__main__":
    main()
