"""The guard's simulator family: the simulator lease and boot rules.

guard.py is the only entry point, and it calls these checks in its fixed order.
Other files reach these names through `guard`.

Rule index (the full entry; guard.py keeps one line):
  simulator-boot-bypass
                       deny. A raw `simctl boot` (through `xcrun` or bare), or an open of
                       Simulator.app (`open -a Simulator`, `open -a Simulator.app`, an `open` of a
                       path that ends in Simulator.app, `open -b com.apple.iphonesimulator`).
                       Judged by the command word on the text alone, before any `simctl list`,
                       and before the rules below. The remedy is `sim-test`. An override
                       lifts it. (sim-test-is-the-one-boot-path)
  simulator-boot-twin
                       deny. A simulator boot that duplicates an idle device.
                       It judges only `xcodebuild -destination` and the simulator MCP `launch` or `attach`.
                       (sweep-shuts-down-idle-simulators)
  simulator-boot-route
                       deny. An `xcodebuild -destination` that names a shut-down simulator. Judged
                       after the twin rule. The remedy is `sim-test` for the `test` action,
                       else the generic destination. An override lifts it. (sim-test-is-the-one-boot-path)
  simulator-boot-lease
                       deny. A simulator MCP `launch` or `attach` of a shut-down device, lock or no lock: no
                       session holds a lease for it. The remedy is `sim-test`. Judged after the twin
                       rule. A launch or attach of a booted device passes. An override lifts it.
                       (sim-test-is-the-one-boot-path)
"""
import importlib
import importlib.machinery
import importlib.util
import os
import re
import shlex
import sys
import time

import guard_core
from guard_core import REDIRECTION, basename, command_indexes, inner_commands, refuse, runner_at, segment_tokens, split_segments
from guard_core import HOOKS_HOME as _HERE


# ------------------------------------------------------------------ simulator boots
#
# Decision sweep-shuts-down-idle-simulators, ruling 4. A boot is an
# `xcodebuild -destination` that names a shut-down simulator, or the simulator MCP tool's `launch`
# or `attach` (which boots a device that is off) naming one. `simctl list` runs only after a call matched as a boot. The idle test is the sweep
# tier's own (`sweep.sim_keep_code`), imported lazily: janitor/sweep.py imports this file.
# A raw `simctl boot` and a Simulator.app open are refused first, on the text alone, by
# `simulator-boot-bypass` (decision sim-test-is-the-one-boot-path, ruling 4).
SIM_MCP = "mcp__Claude_Code_iOS_Simulator__control"


def _simctl_boot_args(word: str, rest: list):
    """The arguments after `simctl boot`, by the command word WORD (`xcrun` or `simctl`), or None when the
    command is no `simctl boot`. The list is empty when xargs feeds the device."""
    if word in ("xcrun", "simctl") and "simctl" in ([word] + rest):
        after = ([word] + rest)[([word] + rest).index("simctl") + 1:]
        if after[:1] == ["boot"]:
            return after[1:]
    return None


def _sim_commands(segment: str):
    """(command word as written, its arguments) at each command of SEGMENT and, through `inner_commands`, of each
    command a wrapper hands on (`bash -c`, `sh -lc`, `sudo`, `$(...)`). The one walk of the simulator rules.
    A quoted or echoed text is not a command and is not read."""
    tokens = segment_tokens(segment)
    if not tokens:
        return
    for start in command_indexes(tokens):
        yield tokens[start], tokens[start + 1:]
    # `sim-test --hold -- CMD` is the sanctioned boot path, so CMD is not read: it may test on the device held.
    for at in command_indexes(tokens):
        word, rest = runner_at(tokens, at)
        if word == "sim-test" and "--" in rest:
            tokens = tokens[:tokens.index("--", len(tokens) - len(rest))]
            break
    for text in inner_commands(tokens):
        for part in split_segments(text):
            yield from _sim_commands(part)


def _xcodebuild_boot_names(rest: list) -> list:
    """The device names or UDIDs the arguments of an `xcodebuild` boot by `-destination`. Empty when it boots none."""
    found = []
    for i, token in enumerate(rest):
        value = rest[i + 1] if token == "-destination" and i + 1 < len(rest) else (
            token[len("-destination="):] if token.startswith("-destination=") else "")
        # The tokens keep no quote marks, so a shell operator glued after the closing quote
        # (`'id=X'&`, `"id=X">/dev/null`, `(cd ios && xcodebuild ... 'OS=17.0')`) is read into the value.
        # Cut it at the first `&`, `<`, `>`, `|` or `;`, then drop each trailing `)` that no `(` opens,
        # so "iPhone SE (3rd generation)" keeps its own paren.
        value = re.split(r"[&<>|;]", value, maxsplit=1)[0]
        while value.endswith(")") and value.count(")") > value.count("("):
            value = value[:-1]
        fields = dict(p.split("=", 1) for p in value.split(",") if "=" in p)
        if "iOS Simulator" in fields.get("platform", "") and (fields.get("id") or fields.get("name")):
            os_ = fields.get("OS", "")  # a numeric OS= filters a name; an id, or OS=latest, filters nothing
            os_ = "" if fields.get("id") or not re.fullmatch(r"[0-9.]+", os_) else os_
            found.append((fields.get("id") or fields["name"], os_))
    return found


def _sim_boots(segment: str) -> list:
    """[(name or (name, OS), remedy)] for each simulator the xcodebuild commands of SEGMENT boot by `-destination`."""
    return [(n, _sim_route_remedy(rest)) for command, rest in _sim_commands(segment)
            if basename(command) == "xcodebuild" for n in _xcodebuild_boot_names(rest)]


def _simulator_app_open(rest: list) -> bool:
    """True when the arguments of an `open` name Simulator.app: `-a Simulator[.app]`, a path that ends in
    Simulator.app, or `-b com.apple.iphonesimulator`. macOS reads these names without case."""
    for i, arg in enumerate(rest):
        low = arg.lower().rstrip("/")
        if re.fullmatch(r"-[A-Za-z]*[ab][A-Za-z]*", arg) and i + 1 < len(rest):  # a cluster (`-ga`, `-an`) with a or b takes the next word
            value = basename(rest[i + 1].rstrip("/"))
            if ("a" in arg and re.sub(r"\.app$", "", value) == "simulator") or (
                    "b" in arg and value == "com.apple.iphonesimulator"):
                return True
        elif low.endswith("/simulator.app") or low == "simulator.app":
            return True
    return False


def sim_bypass_hit(segment: str) -> str:
    """The matched text when one segment boots a simulator outside sim-test, else ''. Judged by the
    command word, at each command of the segment and in each command a wrapper hands on
    (`_sim_commands`), so `bash -c`, `sudo` and `$(...)` are read and a quoted or echoed text is not."""
    for command, rest in _sim_commands(segment):
        word = basename(command)
        if word == "open" and _simulator_app_open(rest):
            return ("open " + " ".join(rest))[:100]
        if _simctl_boot_args(word, rest) is not None:
            return " ".join([command] + rest)[:100]
    return ""


SIM_BYPASS_REASON = (
    "a simulator is booted through `sim-test` alone: it takes the lock of its device, boots, runs the "
    "tests and shuts down. Run `sim-test -scheme <scheme>` instead. "
    "(decision sim-test-is-the-one-boot-path)"
)


# The xcodebuild options that take the next word as their value, written from memory of `man xcodebuild` and
# not checked against it. Any other dash word is a flag with no value, so the word after it can be the action.
# A wrong entry changes only the remedy text, never the verdict. A colon or `=` form
# (`-only-testing:X`, `-scheme=X`) holds its value in the same word and is in no list.
# The one list: hooks/compile_queue.py and hooks/compile-shims read xcodebuild arguments by it too.
SIM_ROUTE_VALUE_FLAGS = frozenset({
    "-project", "-workspace", "-target", "-scheme", "-configuration", "-xcconfig", "-arch", "-sdk", "-toolchain",
    "-destination", "-destination-timeout", "-jobs", "-derivedDataPath", "-resultBundlePath", "-resultBundleVersion",
    "-resultStreamPath", "-archivePath", "-exportPath", "-exportOptionsPlist", "-testPlan", "-xctestrun",
    "-testProductsPath", "-only-testing", "-skip-testing", "-only-test-configuration", "-skip-test-configuration",
    "-testLanguage", "-testRegion", "-test-iterations", "-parallel-testing-enabled", "-parallel-testing-worker-count",
    "-maximum-parallel-testing-workers", "-maximum-concurrent-test-device-destinations",
    "-maximum-concurrent-test-simulator-destinations", "-test-timeouts-enabled",
    "-default-test-execution-time-allowance", "-maximum-test-execution-time-allowance",
    "-test-repetition-relaunch-enabled", "-collect-test-diagnostics", "-enableCodeCoverage",
    "-enableAddressSanitizer", "-enableThreadSanitizer", "-enableUndefinedBehaviorSanitizer",
    "-enablePerformanceTestsDiagnostics", "-localizationPath", "-exportLanguage", "-clonedSourcePackagesDirPath",
    "-packageCachePath", "-scmProvider", "-defaultPackageRegistryURL", "-packageAuthorizationProvider",
    "-authenticationKeyPath", "-authenticationKeyID", "-authenticationKeyIssuerID", "-framework", "-library",
    "-headers", "-debug-symbols", "-output", "-find-executable", "-find-library", "-importPlatform",
    "-downloadPlatform", "-buildVersion", "-architectureVariant", "-exportPlatform", "-platform",
})


def _sim_route_remedy(rest: list) -> str:
    """The remedy for an `xcodebuild -destination` command with arguments REST: `sim-test` with its arguments (no
    -destination, no `test` action: sim-test adds it) when the action is `test`, else the generic
    destination. The action is the word `test` that no option takes as its value. The shell's redirects
    (`2>&1`, `> out.log`) and a lone `&` are no xcodebuild arguments, so the remedy drops them."""
    args, action, skip = [], False, False
    for i, token in enumerate(rest):
        if skip:
            skip = False
        elif token in ("-destination", "&") or token.startswith("-destination="):
            skip = token == "-destination"
        elif re.fullmatch(r"\d*[<>&|]+", token):
            skip = True  # a bare redirect operator (`>`, `2>`, `>&`, `&>`): its target is the next word
        elif REDIRECTION.fullmatch(token):
            pass
        elif token == "test" and not (i and rest[i - 1] in SIM_ROUTE_VALUE_FLAGS):
            action = True
        else:
            args.append(token)
    if action:
        return "Run `sim-test %s` instead." % " ".join(shlex.quote(a) for a in args)
    return "Use `-destination 'generic/platform=iOS Simulator'` instead, and boot nothing."


def sim_lease_holds(session: str, udids: list) -> bool:
    """True when SESSION holds a live sim-lease whose recorded `udid` is every UDID in UDIDS (decision
    sim-test-is-the-one-boot-path, ruling 5). The take that granted the lease found that device by name and wrote its
    udid; a lease with no string udid holds nothing. The liveness test and the read live in bin/sim-lease,
    loaded by path as it has no .py name. An empty session or UDIDS, or any failure to load or read, is False:
    the refusal stands. The read takes no lock and writes nothing, and no bytecode file is written for the load."""
    if not session or not udids:
        return False
    keep = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        path = os.path.join(_HERE, "..", "bin", "sim-lease")
        loader = importlib.machinery.SourceFileLoader("sim_lease", path)
        spec = importlib.util.spec_from_loader("sim_lease", loader)
        lease = importlib.util.module_from_spec(spec)
        loader.exec_module(lease)
        held = {e["udid"].casefold() for e in lease.live_leases()
                if session == e.get("session") and isinstance(e.get("udid"), str)}
    except Exception:
        return False
    finally:
        sys.dont_write_bytecode = keep
    return all(u.casefold() in held for u in udids)


def sim_boot_refusal(tool: str, names: list, remedies: dict = None, session: str = "") -> None:
    """Refuse a boot of any of NAMES when an idle twin is booted. After that
    rule, an `xcodebuild -destination` boot (REMEDIES maps a name to its remedy) is refused as
    simulator-boot-route, and an MCP launch or attach as simulator-boot-lease, unless SESSION holds a live sim-lease whose
    recorded udid is the launched device (sim_lease_holds)."""
    try:
        sys.path.insert(0, os.path.join(_HERE, "..", "janitor"))
        import sweep
    except Exception:
        return  # fail open: no janitor beside this file (a cloud copy)
    if not sweep.sim_available():
        return
    devices = sweep.sim_read_devices()
    if devices is None:
        return
    shut_down = []
    for name in names:
        name, os_ = name if isinstance(name, tuple) else (name, "")  # a destination's OS= picks a runtime
        key = name.strip().casefold()  # a name compares without case or outer spaces; a UDID has no case
        hits = [d for d in devices if key == d["udid"].casefold() or key == d["name"].strip().casefold()]
        if os_:  # not importable from sim_boot_record: its version() is nested in by_name_ok
            hits = [d for d in hits if (v := d["runtime"].split("SimRuntime.")[-1].split("-", 1)[-1].replace("-", ".")) == os_
                    or v.startswith(os_ + ".")] or hits  # no runtime matches: judge them all
        hits = [d for d in hits if d["state"] != "Booted"]
        if not hits:
            continue  # unknown device, or every match already up: not a boot
        booted = [d for d in devices if d["state"] == "Booted"]
        boots, table, now = (sweep.sim_read_boots(os.path.join(guard_core.config_dir(), "state", "sim-boots.jsonl")),
                             sweep._read_ps_table(), time.time())
        for twin, want in ((t, w) for t in booted for w in hits):
            if (twin["udid"] in boots  # an unrecorded device is never idle
                    and (twin["deviceTypeIdentifier"], twin["runtime"]) == (want["deviceTypeIdentifier"], want["runtime"])
                    and sweep.sim_keep_code(twin, boots, table, now) is None):
                refuse(tool, "deny", "simulator-boot-twin",
                       "An idle booted simulator of the same type and runtime exists: %s (%s). Use it "
                       "instead of booting another." % (twin["name"], twin["udid"]), name)
        shut_down.append((name, [h["udid"] for h in hits]))
    for name, udids in shut_down:
        if tool == SIM_MCP:
            if sim_lease_holds(session, udids):
                continue  # this session's live lease is for this very device: the boot is under the lease
            refuse(tool, "deny", "simulator-boot-lease",
                   "A launch or attach of the shut-down simulator %s boots it with no lease from the queue that "
                   "all repos on this Mac share. Run `sim-test`, which takes a lease before it boots, "
                   "or launch a simulator that is already booted. "
                   "A lease taken before leases held a device grants no launch: take it again with "
                   "`sim-lease take --device duo|pro --pid PID --session ID`. "
                   "(decision sim-test-is-the-one-boot-path)" % name, name)
        elif (remedies or {}).get(name):
            refuse(tool, "deny", "simulator-boot-route",
                   "`xcodebuild -destination` boots %s outside the `sim-test` lock. %s "
                   "(decision sim-test-is-the-one-boot-path)" % (name, remedies[name]), name)


# INSTALL_ID = "uninstalled"
