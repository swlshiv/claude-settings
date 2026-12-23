"""Tests for phone_install.py: install a signed .ipa onto the owner's iPhone over the tailnet, run
from an ubuntu CI job, and check the phone's pairing with --check. The class ActionWiring pins action.yml.

Pinned: a CI build lands on the phone directly, so the success path awaits the install (case 8).
The check reads DeviceName with an awaited get_value(key="DeviceName"), as the real get_value is a coroutine
in pymobiledevice3 11.50.3 (case 18). The fake's display_name is a decoy: a tool that prints it fails case 18.
A tool that reads another attribute, such as the cached short_info, also fails case 18, because the fake has
no such attribute. That is a choice of path, made here on purpose.

Cases, one method each:
  1  the pair record reaches create_using_tcp as a dict decoded from env PHONE_PAIR_RECORD
  2  create_using_tcp is called with autopair=False
  3  a refused dial (ConnectionRefusedError or OSError) exits nonzero and names the host and port 62078
  4  an unpaired client exits nonzero, names the host and installs nothing
  6  a missing .ipa names its path and refuses before any dial
  7  a missing, invalid or truncated PHONE_PAIR_RECORD names the env var, refuses before any dial, and
     prints no traceback and no record bytes
  8  success awaits install_from_local with the .ipa path and exits 0
  9  the module imports with pymobiledevice3 absent, and loads no package at import time
  10 a non-OSError error from the dial names the host, prints no traceback and no record bytes
  11 a record with a trailing newline (macOS `base64` output) is accepted, dials and installs
  12 a record wrapped at 76 columns (other encoders) is accepted, dials and installs
  13 a plist with a malformed <date> or a bogus encoding refuses before any dial, names
     PHONE_PAIR_RECORD, and prints no traceback and no record bytes
  14 an install that raises a library error (FAKE_MODE=install_error) names the host, exits nonzero,
     prints no traceback, no record bytes and no success line
  15 a record with one non-whitespace junk character refuses before any dial, names PHONE_PAIR_RECORD,
     and prints no record bytes
  16 --check dials with the decoded record and autopair=False, and needs no --ipa
  17 --check refuses an unpaired client: exit 1, one stderr line naming the host and port, no stdout,
     and reads no name first
  18 --check prints one stdout line that holds the DeviceName value, read by an awaited get_value, exits 0
  19 --check never constructs InstallationProxyService and installs nothing
  20 --check refuses a missing, invalid or truncated PHONE_PAIR_RECORD as install does (the case 7 table)
  21 a library error from the dial or from get_value during --check exits 1 with one stderr line, no
     traceback, no library text and no record bytes
  22 --check with --ipa is a usage error: exit 2, names both flags, dials nothing
  23 without --check, --ipa stays required (a guard: the requirement exists already and must survive)
  24 a refused or unreachable dial during --check exits nonzero and names the host and port 62078
  25 a failed --check, for every failure mode, never says "install" on stderr
  26 --check with no DeviceName (get_value returns None) exits 1, prints one stderr line and no "DeviceName None"
  control:the fake logs a direct dial and an awaited install, so the logs this file reads are trusted
           (green on any commit)
  control also checks one InstallationProxyService construction and the dial's logged fields.
  control_name: the fake logs an awaited get_value(key="DeviceName") and returns the name (green on any commit)
Case 5, no failure path prints any byte of the record, runs inside cases 3, 4, 6, 7, 10, 13, 14, 15,
17, 18, 20, 21, 24 and 26.

No device, no network. A fake pymobiledevice3 package is written into each case folder. The tool runs in a
child process that puts the fake first on sys.path, so a tool that is missing or wrong fails on its exit and
its output, never inside this test process. The fake appends one JSON line per dial, per install, per
InstallationProxyService construction and per get_value to a log; no line means the tool made no such call.
Each case asserts that the tool reached its step first, then the subject (P7).

The fake's autopair default is True, so a tool that omits the argument fails case 2.
"""

import base64
import collections
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

RUN_FOLDER = Path(_test_temp.run_folder())
TOOL = os.environ.get("PHONE_INSTALL_SCRIPT") or str(HERE / "phone_install.py")
HOST = "192.0.2.10"
PORT = 62078
ENV_DROP = (
    "PHONE_PAIR_RECORD",
    "FAKE_MODE",
    "FAKE_LOG",
    "FAKE_PKG_DIR",
    "FAKE_DEVICE_NAME",
    "FAKE_LIBRARY_TEXT",
)

# Dummy values only. No real pair record or key is written in this file.
RECORD = {
    "HostID": "DUMMY-HOST-ID-0001",
    "SystemBUID": "DUMMY-BUID-0002",
    "HostPrivateKey": b"DUMMY-PRIVATE-KEY-0003",
    "HostCertificate": b"DUMMY-CERT-0004",
}
DEVICE_NAME = "DUMMY-DEVICE-NAME-0008"  # what the fake's get_value returns for key DeviceName
LIBRARY_TEXT = (
    "LIBRARY-TEXT-0010"  # the fake's library error message starts with it: no tool may print it
)


def b64(data):
    return base64.b64encode(data).decode("ascii")


RECORD_PLIST = plistlib.dumps(RECORD).decode("ascii")
RECORD_B64 = b64(RECORD_PLIST.encode("ascii"))
RECORD_LEAKS = (
    ("base64 of the record", RECORD_B64),
    ("the record plist", RECORD_PLIST),
    ("HostID value", RECORD["HostID"]),
    ("HostPrivateKey value", RECORD["HostPrivateKey"].decode("ascii")),
    ("HostCertificate value", RECORD["HostCertificate"].decode("ascii")),
)
# Valid base64 of XML cut off right after the HostID value, so the broken plist still carries a value.
TRUNCATED_XML = RECORD_PLIST[: RECORD_PLIST.index(RECORD["HostID"]) + len(RECORD["HostID"])]
# (label, PHONE_PAIR_RECORD value or None for unset, text the refusal must not echo)
BAD_RECORDS = (
    ("unset", None, None),
    ("empty", "", None),
    ("not base64", "!!DUMMY-NOT-BASE64-0005!!", None),
    ("base64 of not a plist", b64(b"DUMMY-NOT-A-PLIST-0006"), "DUMMY-NOT-A-PLIST-0006"),
    (
        "plist that is not a dict",
        b64(plistlib.dumps(["DUMMY-LIST-0007"])),
        "DUMMY-LIST-0007",
    ),
    ("base64 of truncated plist", b64(TRUNCATED_XML.encode("ascii")), None),
)

# The same base64 as other encoders print it: lines of 76 columns, joined by newlines, no trailing newline.
RECORD_B64_76 = "\n".join(RECORD_B64[i : i + 76] for i in range(0, len(RECORD_B64), 76))

FAKE_LOCKDOWN = r'''
import json
import os


def log(entry):
    with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


class FakeLockdown:
    def __init__(self, paired, pair_record):
        self.paired = paired
        self.pair_record = pair_record

    @property
    def display_name(self):
        # The real property is the marketing name of the product type, not DeviceName.
        return "DUMMY-DISPLAY-NAME-0009"

    async def get_value(self, domain=None, key=None):
        # The real get_value is a coroutine. A call that is never awaited logs nothing and returns no name.
        log({"event": "get_value", "domain": domain, "key": key})
        if os.environ.get("FAKE_MODE") == "get_value_error":
            raise LockdownError(os.environ["FAKE_LIBRARY_TEXT"] + " reply quoted the pair record")
        if os.environ.get("FAKE_MODE") == "no_name":
            return None  # the phone holds no DeviceName
        return os.environ["FAKE_DEVICE_NAME"] if key == "DeviceName" else None


class LockdownError(Exception):
    """A library error type, not an OSError. Its message quotes the record, as a real one may."""


async def create_using_tcp(hostname=None, autopair=True, pair_record=None, **kwargs):
    record = pair_record if isinstance(pair_record, dict) else {}
    log({
        "event": "create_using_tcp",
        "hostname": hostname,
        "autopair": autopair,
        "pair_record_type": type(pair_record).__name__,
        "pair_record_keys": sorted(record),
        "HostID": record.get("HostID"),
    })
    mode = os.environ.get("FAKE_MODE", "ok")
    if mode == "refused":
        raise ConnectionRefusedError(111, "Connection refused")
    if mode == "oserror":
        raise OSError(113, "No route to host")
    if mode == "library_error":
        raise LockdownError(os.environ["FAKE_LIBRARY_TEXT"] + " reply quoted the pair record: %r" % (pair_record,))
    return FakeLockdown(paired=mode != "unpaired", pair_record=record)
'''

FAKE_INSTALL = r"""
import os

from pymobiledevice3.lockdown import log


class InstallError(Exception):
    # A library error type from the install. Its message quotes the record, as a real one may.
    pass


class InstallationProxyService:
    def __init__(self, lockdown=None, **kwargs):
        self.lockdown = lockdown
        log({"event": "installation_proxy_init"})

    async def install_from_local(self, ipa_path, *args, **kwargs):
        # The library's install_from_local is a coroutine. A call that is never awaited logs nothing.
        log({"event": "install_from_local", "path": str(ipa_path)})
        if os.environ.get("FAKE_MODE") == "install_error":
            raise InstallError("install reply quoted the pair record: %r" % (self.lockdown.pair_record,))
"""

# The child process. `mode` picks the path; `path` is the tool or the fake's caller.
LAUNCHER = r"""
import asyncio
import os
import runpy
import sys

mode, path, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
if mode == "control":
    sys.path.insert(0, os.environ["FAKE_PKG_DIR"])
    from pymobiledevice3 import lockdown
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    async def direct():
        client = await lockdown.create_using_tcp(hostname=rest[0], autopair=False, pair_record={"HostID": "DUMMY-HOST-ID-0001"})
        await InstallationProxyService(lockdown=client).install_from_local("control.ipa")

    asyncio.run(direct())
elif mode == "control_name":
    sys.path.insert(0, os.environ["FAKE_PKG_DIR"])
    from pymobiledevice3 import lockdown

    async def read_name():
        client = await lockdown.create_using_tcp(hostname=rest[0], autopair=False, pair_record={"HostID": "DUMMY-HOST-ID-0001"})
        name = await client.get_value(key="DeviceName")
        print("NAME=%s" % name)

    asyncio.run(read_name())
elif mode == "import_blocked":
    sys.modules["pymobiledevice3"] = None  # an import of the package raises ImportError
    runpy.run_path(path, run_name="phone_install_import")
elif mode == "import_fake":
    sys.path.insert(0, os.environ["FAKE_PKG_DIR"])
    runpy.run_path(path, run_name="phone_install_import")
    print("PACKAGE_IMPORTED_AT_LOAD=%s" % ("pymobiledevice3" in sys.modules))
else:
    sys.path.insert(0, os.environ["FAKE_PKG_DIR"])
    sys.argv = [path, *rest]
    runpy.run_path(path, run_name="__main__")
"""

Run = collections.namedtuple(
    "Run", ("rc", "text", "out", "err", "dials", "installs", "inits", "reads")
)


def write_fake(root):
    pkg = root / "pymobiledevice3"
    (pkg / "services").mkdir(parents=True)
    for rel, text in (
        ("__init__.py", ""),
        ("services/__init__.py", ""),
        ("lockdown.py", FAKE_LOCKDOWN),
        ("services/installation_proxy.py", FAKE_INSTALL),
    ):
        (pkg / rel).write_text(text, encoding="utf-8")


def make_case(ipa=True):
    folder = Path(tempfile.mkdtemp(dir=RUN_FOLDER))
    write_fake(folder / "fake")
    ipa_path = folder / "phone.ipa"
    if ipa:
        ipa_path.write_bytes(b"DUMMY-IPA-BYTES")
    return folder, ipa_path


def read_log(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []  # no call was logged
    return [json.loads(line) for line in lines]


def run(folder, argv=(), env=None, mode="tool"):
    child_env = {k: v for k, v in os.environ.items() if k not in ENV_DROP}
    child_env.update(env or {})
    child_env["FAKE_PKG_DIR"] = str(folder / "fake")
    child_env["FAKE_LOG"] = str(folder / "fake.log")
    child_env["FAKE_DEVICE_NAME"] = DEVICE_NAME
    child_env["FAKE_LIBRARY_TEXT"] = LIBRARY_TEXT
    proc = subprocess.run(
        [sys.executable, "-c", LAUNCHER, mode, TOOL, *argv],
        cwd=str(folder),
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )
    entries = read_log(folder / "fake.log")

    def events(name):
        return [e for e in entries if e["event"] == name]

    return Run(
        proc.returncode,
        proc.stdout + proc.stderr,
        proc.stdout,
        proc.stderr,
        events("create_using_tcp"),
        events("install_from_local"),
        events("installation_proxy_init"),
        events("get_value"),
    )


def tool_args(ipa):
    return ["--host", HOST, "--ipa", str(ipa)]


def check_args():
    return ["--check", "--host", HOST]


def error_lines(err):
    """The stderr lines that are not argparse's usage text, which lists every option the tool has."""
    return [line for line in err.splitlines() if not line.startswith(("usage:", " "))]


def assert_check_mode(test, r):
    # Scope first: a tool with no --check mode exits 2 on the unknown option, before any subject is read.
    test.assertNotEqual(r.rc, 2, "the tool has no --check mode: it exits 2, a usage error")


def assert_record_dialed(test, r):
    """The pair record reaches the dial as a dict decoded from env PHONE_PAIR_RECORD (cases 1, 16)."""
    test.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
    dial = r.dials[0]
    test.assertEqual(
        dial["pair_record_type"],
        "dict",
        "the pair record did not reach create_using_tcp as a dict",
    )
    test.assertEqual(
        dial["pair_record_keys"],
        sorted(RECORD),
        "the pair record keys are not those of PHONE_PAIR_RECORD",
    )
    test.assertEqual(
        dial["HostID"],
        RECORD["HostID"],
        "the pair record value is not the decoded PHONE_PAIR_RECORD value",
    )


def assert_autopair_false(test, r):
    """The dial is made with autopair=False (cases 2, 16)."""
    test.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
    test.assertIs(
        r.dials[0]["autopair"], False, "create_using_tcp was not called with autopair=False"
    )


def assert_no_record_text(test, r):
    for label, needle in RECORD_LEAKS:
        test.assertNotIn(needle, r.text, f"a failure path prints the pair record ({label})")


def assert_bad_record_refusal(test, r, value, text):
    """The refusal for a bad PHONE_PAIR_RECORD: names the env var, dials nothing, echoes nothing (cases 7, 20)."""
    test.assertIn("PHONE_PAIR_RECORD", r.text, "the refusal does not name PHONE_PAIR_RECORD")
    test.assertNotEqual(r.rc, 0, "a bad PHONE_PAIR_RECORD exits 0")
    test.assertEqual(r.dials, [], "a bad PHONE_PAIR_RECORD still dialed the phone")
    test.assertNotIn("Traceback", r.text, "a bad PHONE_PAIR_RECORD prints a traceback")
    assert_no_record_text(test, r)
    for leaked in filter(None, (value, text)):
        test.assertNotIn(leaked, r.text, "the refusal echoes PHONE_PAIR_RECORD")


def assert_accepted_and_installed(test, r, ipa):
    test.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
    test.assertEqual(
        r.dials[0]["HostID"],
        RECORD["HostID"],
        "the dialed record is not the decoded PHONE_PAIR_RECORD",
    )
    test.assertEqual(
        [e["path"] for e in r.installs],
        [str(ipa)],
        "install_from_local was not called once with the .ipa path",
    )
    test.assertEqual(r.rc, 0, "the accepted record exits nonzero")


class PhoneInstall(unittest.TestCase):
    def test_1_record_reaches_the_dial_as_a_dict_decoded_from_env(self):
        folder, ipa = make_case()
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64})
        assert_record_dialed(self, r)

    def test_2_dial_is_made_with_autopair_false(self):
        folder, ipa = make_case()
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64})
        assert_autopair_false(self, r)

    def test_3_refused_dial_exits_nonzero_and_names_host_and_port(self):
        for error in ("refused", "oserror"):
            with self.subTest(error=error):
                folder, ipa = make_case()
                r = run(
                    folder,
                    tool_args(ipa),
                    env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": error},
                )
                self.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
                self.assertIn(HOST, r.text, "the refused dial does not name the host")
                self.assertIn(str(PORT), r.text, "the refused dial does not name port 62078")
                self.assertNotEqual(r.rc, 0, "a refused dial exits 0")
                assert_no_record_text(self, r)

    def test_4_unpaired_client_exits_nonzero_names_host_and_installs_nothing(self):
        folder, ipa = make_case()
        r = run(
            folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": "unpaired"}
        )
        self.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
        self.assertIn(HOST, r.text, "the unpaired refusal does not name the host")
        self.assertNotEqual(r.rc, 0, "an unpaired client exits 0")
        self.assertEqual(r.installs, [], "install_from_local ran on an unpaired client")
        assert_no_record_text(self, r)

    def test_6_missing_ipa_names_its_path_and_dials_nothing(self):
        folder, ipa = make_case(ipa=False)
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64})
        self.assertIn(str(ipa), r.text, "the refusal does not name the missing .ipa path")
        self.assertNotEqual(r.rc, 0, "a missing .ipa exits 0")
        self.assertEqual(r.dials, [], "a missing .ipa still dialed the phone")
        assert_no_record_text(self, r)

    def test_7_missing_or_invalid_pair_record_names_the_env_var_and_dials_nothing(self):
        for label, value, text in BAD_RECORDS:
            with self.subTest(case=label):
                folder, ipa = make_case()
                env = {} if value is None else {"PHONE_PAIR_RECORD": value}
                r = run(folder, tool_args(ipa), env=env)
                assert_bad_record_refusal(self, r, value, text)

    def test_8_success_installs_the_ipa_and_exits_0(self):
        folder, ipa = make_case()
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64})
        self.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
        self.assertEqual(
            [e["path"] for e in r.installs],
            [str(ipa)],
            "install_from_local was not called once with the .ipa path",
        )
        self.assertEqual(r.rc, 0, "the success path exits nonzero")

    def test_9_imports_with_pymobiledevice3_absent_and_loads_no_package_at_import(self):
        folder, _ = make_case()
        blocked = run(folder, mode="import_blocked")
        self.assertEqual(
            blocked.rc, 0, "phone_install.py did not import with pymobiledevice3 absent"
        )
        loaded = run(folder, mode="import_fake")
        self.assertEqual(loaded.rc, 0, "phone_install.py did not import with the fake on sys.path")
        self.assertIn(
            "PACKAGE_IMPORTED_AT_LOAD=False",
            loaded.text.splitlines(),
            "phone_install.py loads pymobiledevice3 at import time, not lazily",
        )

    def test_10_library_error_from_the_dial_names_host_and_prints_no_traceback_or_record(self):
        folder, ipa = make_case()
        r = run(
            folder,
            tool_args(ipa),
            env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": "library_error"},
        )
        self.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
        self.assertIn(HOST, r.text, "the library error from the dial does not name the host")
        self.assertNotEqual(r.rc, 0, "a library error from the dial exits 0")
        self.assertNotIn("Traceback", r.text, "a library error from the dial prints a traceback")
        assert_no_record_text(self, r)

    def test_11_record_with_a_trailing_newline_is_accepted_and_dials(self):
        folder, ipa = make_case()
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64 + "\n"})
        assert_accepted_and_installed(self, r, ipa)

    def test_12_record_wrapped_at_76_columns_is_accepted_and_dials(self):
        folder, ipa = make_case()
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": RECORD_B64_76})
        assert_accepted_and_installed(self, r, ipa)

    def test_13_malformed_plist_refuses_before_any_dial_and_prints_no_traceback_or_record(self):
        date_plist = RECORD_PLIST.replace(
            "</dict>", "<key>Escrow</key><date>DUMMY-NOT-A-DATE-0008</date></dict>"
        )
        bogus_encoding = (
            '<?xml version="1.0" encoding="DUMMY-BOGUS-ENCODING-0009"?>'
            + RECORD_PLIST.split("?>", 1)[1]
        )
        cases = (
            ("malformed date (AttributeError in plistlib)", date_plist),
            ("bogus encoding (LookupError in expat)", bogus_encoding),
        )
        for label, text in cases:
            with self.subTest(case=label):
                folder, ipa = make_case()
                r = run(
                    folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": b64(text.encode("ascii"))}
                )
                self.assertNotEqual(r.rc, 0, "a malformed PHONE_PAIR_RECORD exits 0")
                self.assertEqual(
                    r.dials, [], "a malformed PHONE_PAIR_RECORD still dialed the phone"
                )
                self.assertNotIn(
                    "Traceback", r.text, "a malformed PHONE_PAIR_RECORD prints a traceback"
                )
                self.assertIn(
                    "PHONE_PAIR_RECORD", r.text, "the refusal does not name PHONE_PAIR_RECORD"
                )
                assert_no_record_text(self, r)

    def test_14_install_library_error_names_host_and_prints_no_traceback_record_or_success(self):
        folder, ipa = make_case()
        r = run(
            folder,
            tool_args(ipa),
            env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": "install_error"},
        )
        self.assertEqual(len(r.dials), 1, "the tool did not dial the phone once")
        self.assertEqual(
            [e["path"] for e in r.installs],
            [str(ipa)],
            "the tool did not reach install_from_local with the .ipa path",
        )
        self.assertIn(HOST, r.text, "the install library error does not name the host")
        self.assertNotEqual(r.rc, 0, "an install library error exits 0")
        self.assertNotIn("Traceback", r.text, "an install library error prints a traceback")
        self.assertNotIn(
            "phone_install: installed", r.text, "an install library error prints the success line"
        )
        assert_no_record_text(self, r)

    def test_15_record_with_a_junk_character_is_refused_before_any_dial(self):
        folder, ipa = make_case()
        junk = RECORD_B64[:20] + "!" + RECORD_B64[20:]
        r = run(folder, tool_args(ipa), env={"PHONE_PAIR_RECORD": junk})
        self.assertEqual(r.dials, [], "a record with a junk character still dialed the phone")
        self.assertNotEqual(r.rc, 0, "a record with a junk character exits 0")
        self.assertIn("PHONE_PAIR_RECORD", r.text, "the refusal does not name PHONE_PAIR_RECORD")
        assert_no_record_text(self, r)

    def test_16_check_dials_with_the_decoded_record_and_autopair_false_and_needs_no_ipa(self):
        folder, _ = make_case(ipa=False)
        r = run(folder, check_args(), env={"PHONE_PAIR_RECORD": RECORD_B64})
        assert_check_mode(self, r)
        assert_record_dialed(self, r)
        assert_autopair_false(self, r)

    def test_17_check_refuses_an_unpaired_client_with_one_stderr_line_and_no_stdout(self):
        folder, _ = make_case(ipa=False)
        r = run(
            folder, check_args(), env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": "unpaired"}
        )
        assert_check_mode(self, r)
        self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
        self.assertEqual(r.reads, [], "the check read DeviceName from a client that is not paired")
        self.assertEqual(r.rc, 1, "an unpaired check does not exit 1")
        self.assertEqual(
            len(r.err.splitlines()), 1, "an unpaired check does not print one stderr line"
        )
        self.assertIn(HOST, r.err, "the unpaired refusal does not name the host")
        self.assertIn(str(PORT), r.err, "the unpaired refusal does not name port 62078")
        self.assertEqual(r.out, "", "an unpaired check printed to stdout")
        assert_no_record_text(self, r)

    def test_18_check_prints_one_stdout_line_holding_the_device_name_and_exits_0(self):
        folder, _ = make_case(ipa=False)
        r = run(folder, check_args(), env={"PHONE_PAIR_RECORD": RECORD_B64})
        assert_check_mode(self, r)
        self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
        self.assertEqual(
            [e["key"] for e in r.reads],
            ["DeviceName"],
            "the check did not read DeviceName with one awaited get_value",
        )
        self.assertEqual(r.rc, 0, "the check on a paired phone does not exit 0")
        self.assertEqual(len(r.out.splitlines()), 1, "the check did not print one stdout line")
        self.assertIn(DEVICE_NAME, r.out, "the stdout line does not hold the DeviceName value")
        assert_no_record_text(self, r)

    def test_19_check_never_constructs_the_install_service_and_installs_nothing(self):
        folder, _ = make_case(ipa=False)
        r = run(folder, check_args(), env={"PHONE_PAIR_RECORD": RECORD_B64})
        assert_check_mode(self, r)
        self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
        self.assertEqual(r.inits, [], "the check constructed InstallationProxyService")
        self.assertEqual(r.installs, [], "the check installed something")

    def test_20_check_refuses_a_bad_pair_record_as_install_does(self):
        for label, value, text in BAD_RECORDS:
            with self.subTest(case=label):
                folder, _ = make_case(ipa=False)
                env = {} if value is None else {"PHONE_PAIR_RECORD": value}
                r = run(folder, check_args(), env=env)
                assert_check_mode(self, r)
                assert_bad_record_refusal(self, r, value, text)

    def test_21_library_error_during_the_check_exits_1_with_no_library_text(self):
        for mode in ("library_error", "get_value_error"):
            with self.subTest(mode=mode):
                folder, _ = make_case(ipa=False)
                r = run(
                    folder,
                    check_args(),
                    env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": mode},
                )
                assert_check_mode(self, r)
                self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
                self.assertEqual(r.rc, 1, "a library error during the check does not exit 1")
                self.assertEqual(
                    len(r.err.splitlines()),
                    1,
                    "a library error during the check does not print one stderr line",
                )
                self.assertNotIn(
                    "Traceback", r.text, "a library error during the check prints a traceback"
                )
                self.assertNotIn(
                    LIBRARY_TEXT,
                    r.text,
                    "a library error during the check prints the library's text",
                )
                assert_no_record_text(self, r)

    def test_22_check_with_ipa_is_a_usage_error_that_names_both_flags_and_dials_nothing(self):
        folder, ipa = make_case()
        r = run(
            folder,
            [*check_args(), "--ipa", str(ipa)],
            env={"PHONE_PAIR_RECORD": RECORD_B64},
        )
        self.assertEqual(r.rc, 2, "--check with --ipa does not exit 2 as a usage error")
        self.assertEqual(r.dials, [], "--check with --ipa dialed the phone")
        self.assertEqual(r.installs, [], "--check with --ipa installed something")
        self.assertTrue(
            any("--check" in line and "--ipa" in line for line in error_lines(r.err)),
            "the usage error does not name both --check and --ipa",
        )

    def test_23_ipa_stays_required_without_check(self):
        # A guard, not a new claim: the requirement for --ipa must survive the optional --check mode.
        folder, _ = make_case(ipa=False)
        r = run(folder, ["--host", HOST], env={"PHONE_PAIR_RECORD": RECORD_B64})
        self.assertEqual(r.rc, 2, "a call with neither --check nor --ipa does not exit 2")
        self.assertTrue(
            any("--ipa" in line for line in error_lines(r.err)),
            "the usage error does not name --ipa as required",
        )
        self.assertEqual(r.dials, [], "a call with no --ipa dialed the phone")

    def test_24_refused_or_unreachable_dial_during_the_check_names_host_and_port(self):
        for error in ("refused", "oserror"):
            with self.subTest(error=error):
                folder, _ = make_case(ipa=False)
                r = run(
                    folder,
                    check_args(),
                    env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": error},
                )
                assert_check_mode(self, r)
                self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
                self.assertIn(
                    HOST, r.err, "the failed dial during the check does not name the host"
                )
                self.assertIn(
                    str(PORT), r.err, "the failed dial during the check does not name port 62078"
                )
                self.assertNotEqual(r.rc, 0, "a failed dial during the check exits 0")
                assert_no_record_text(self, r)

    def test_25_failed_check_never_says_install_on_stderr(self):
        for mode in (
            "library_error",
            "get_value_error",
            "refused",
            "oserror",
            "unpaired",
            "no_name",
        ):
            with self.subTest(mode=mode):
                folder, _ = make_case(ipa=False)
                r = run(
                    folder,
                    check_args(),
                    env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": mode},
                )
                assert_check_mode(self, r)
                self.assertNotEqual(r.rc, 0, "a failed check exits 0")
                # The tool's own name, phone_install, holds the word, so it is stripped before the check.
                message = r.err.lower().replace("phone_install", "")
                self.assertNotIn("install", message, "a failed --check says install on stderr")

    def test_26_check_refuses_a_phone_with_no_device_name(self):
        folder, _ = make_case(ipa=False)
        r = run(
            folder,
            check_args(),
            env={"PHONE_PAIR_RECORD": RECORD_B64, "FAKE_MODE": "no_name"},
        )
        assert_check_mode(self, r)
        self.assertEqual(len(r.dials), 1, "the check did not dial the phone once")
        self.assertEqual(len(r.reads), 1, "the check did not read DeviceName once")
        self.assertEqual(r.rc, 1, "a check with no DeviceName does not exit 1")
        self.assertEqual(
            len(r.err.splitlines()),
            1,
            "a check with no DeviceName does not print one stderr line",
        )
        self.assertNotIn(
            "DeviceName None", r.text, "a check with no DeviceName prints DeviceName None"
        )
        self.assertEqual(r.out, "", "a check with no DeviceName printed to stdout")
        assert_no_record_text(self, r)

    def test_control_the_fake_logs_a_direct_dial_and_an_awaited_install(self):
        folder, _ = make_case()
        r = run(folder, [HOST], mode="control")
        self.assertEqual(r.rc, 0, "the fake did not run when called directly")
        self.assertEqual(len(r.installs), 1, "the fake did not log an awaited install")
        self.assertEqual(
            len(r.inits),
            1,
            "the fake did not log exactly one InstallationProxyService construction",
        )
        self.assertEqual(len(r.dials), 1, "the fake did not log a direct dial")
        self.assertIs(r.dials[0]["autopair"], False, "the fake did not log autopair=False")
        self.assertEqual(r.dials[0]["hostname"], HOST, "the fake did not log the hostname")
        self.assertEqual(
            r.dials[0]["pair_record_type"], "dict", "the fake did not log a dict pair record"
        )

    def test_control_name_the_fake_logs_an_awaited_device_name_read(self):
        folder, _ = make_case(ipa=False)
        r = run(folder, [HOST], mode="control_name")
        self.assertEqual(r.rc, 0, "the fake did not run when called directly")
        self.assertEqual(len(r.reads), 1, "the fake did not log an awaited get_value")
        self.assertEqual(r.reads[0]["key"], "DeviceName", "the fake did not log the DeviceName key")
        self.assertIn(
            f"NAME={DEVICE_NAME}",
            r.out,
            "the fake did not return the DeviceName value when awaited",
        )


def steps():
    """{name: text} for each step of action.yml, in file order."""
    body = (HERE / "action.yml").read_text(encoding="utf-8").split("\n  steps:\n", 1)[1]
    blocks = re.split(r"(?m)^    - name: ", body)[1:]
    return {b.split("\n", 1)[0]: b for b in blocks}


class ActionWiring(unittest.TestCase):
    INSTALL = "Check the pairing or install"

    def test_pip_runs_before_the_runner_joins_the_tailnet(self):
        names = list(steps())
        self.assertLess(names.index("Install the pinned library"), names.index("Join the tailnet"))
        self.assertIn("--require-hashes", steps()["Install the pinned library"])
        self.assertEqual(names[-1], self.INSTALL)

    def test_only_the_last_step_gets_the_pair_record(self):
        holding = [n for n, b in steps().items() if "inputs.pair-record" in b]
        self.assertEqual(holding, [self.INSTALL])

    def test_the_input_step_refuses_an_empty_ipa_and_a_check_with_an_ipa(self):
        # A broken glob hands the action an empty ipa: that must fail, never turn into a check that passes.
        block = steps()["Check the inputs"].split("run: |\n", 1)[1].split("\n\n", 1)[0]
        script = textwrap.dedent(block)
        for check, ipa, ok in (
            ("false", "", False),
            ("false", "a.ipa", True),
            ("true", "", True),
            ("true", "a.ipa", False),
            ("True", "", False),
            ("", "a.ipa", False),
        ):
            with self.subTest(check=check, ipa=ipa):
                done = subprocess.run(
                    ["bash", "-e", "-c", script],
                    env={**os.environ, "CHECK": check, "IPA": ipa},
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)


    def test_the_last_step_runs_the_tool_in_the_mode_check_names(self):
        block = steps()[self.INSTALL].split("run: |\n", 1)[1]
        for check, mode in (("false", ["--ipa", "a b.ipa"]), ("true", ["--check"])):
            with self.subTest(check=check):
                temp = Path(tempfile.mkdtemp(dir=RUN_FOLDER))
                stub = temp / "phone-install" / "bin" / "python"
                stub.parent.mkdir(parents=True)
                # The stub prints one argument per line and exits 7, so the step's exit is the tool's.
                stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 7\n', encoding="utf-8")
                stub.chmod(0o755)
                done = subprocess.run(
                    ["bash", "-e", "-c", textwrap.dedent(block)],
                    env={
                        **os.environ,
                        "RUNNER_TEMP": str(temp),
                        "CHECK": check,
                        "HOST": HOST,
                        "IPA": "a b.ipa" if check == "false" else "",
                        "TOOL": "the-tool.py",
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(done.returncode, 7, done.stderr)
                self.assertEqual(done.stdout.splitlines(), ["the-tool.py", "--host", HOST, *mode])


if __name__ == "__main__":
    unittest.main()
