"""Install a signed .ipa onto the owner's iPhone over the tailnet, from an ubuntu CI job.

Usage: PHONE_PAIR_RECORD=<base64 plist> python3 phone_install.py --host HOST (--ipa PATH | --check)

HOST is the phone's tailnet address. The tool dials its lockdown service on port 62078 with the pair record
that env PHONE_PAIR_RECORD holds (a base64 plist of the record dict), then installs PATH through the
installation proxy. Exit 0 means the phone took the .ipa. Any refusal exits 1 with one line on stderr.

With --check (and no --ipa) the tool dials the same way, refuses a client that is not paired, reads the
phone's DeviceName, prints it on one stdout line and exits 0. It installs nothing and never builds the
installation proxy. Giving both --check and --ipa is a usage error.

Order of steps: the .ipa check, then the record decode, then the dial. A refusal before the dial never
touches the network. The dial uses autopair=False: with a rejected record the library returns a client with
`paired` False and no error, so the tool checks `paired` and installs nothing on a client that is not paired.

The pair record is a credential. It is read only from the env var, decoded to a dict in memory, and never
printed, logged or written to a file. Every error names the host, the port and the env var name, never a
value, and never the text of a library error, which may quote the record.

The one home of the Linux install for every app repo (decision `ios-ship-is-one-shared-tool`): action.yml beside this
file calls it. It is not in bin/ios-ship, which is macOS bash. The install needs pymobiledevice3, pinned with hashes in
requirements.txt.

pymobiledevice3 is imported inside functions, so the module loads on a machine that lacks the package.
"""

import argparse
import asyncio
import base64
import os
import plistlib
import re
import sys
from pathlib import Path

ENV_VAR = "PHONE_PAIR_RECORD"
LOCKDOWN_PORT = 62078


def fail(message):
    print(f"phone_install: {message}", file=sys.stderr)
    return 1


def load_pair_record():
    """The pair record dict from the env var, or None when it is unset, empty or not a plist dict."""
    raw = os.environ.get(ENV_VAR, "")
    if not raw:
        return None
    # A secret store or `base64` adds a trailing newline or wraps at 76 columns; other junk still fails validate.
    packed = re.sub(r"[ \t\r\n\f\v]+", "", raw)
    try:
        record = plistlib.loads(base64.b64decode(packed, validate=True))
    # plistlib and expat raise ExpatError, AttributeError (bad <date>), LookupError (bad encoding) and more;
    # any parse failure is a refusal, and a message may quote the record, so none is kept.
    except Exception:  # noqa: BLE001
        return None
    return record if isinstance(record, dict) else None


class NotPaired(Exception):
    """The phone returned a client that holds no paired session."""


class NoDeviceName(Exception):
    """The phone answered the DeviceName read with no usable name."""


async def dial(host, record):
    """A paired lockdown client, or NotPaired. Runs inside the caller's event loop."""
    from pymobiledevice3.lockdown import create_using_tcp

    client = await create_using_tcp(
        hostname=host, port=LOCKDOWN_PORT, autopair=False, pair_record=record
    )
    if not getattr(client, "paired", False):
        raise NotPaired
    return client


async def dial_and_install(host, record, ipa):
    """Dial and install inside one event loop: the TCP stream belongs to the loop that opened it."""
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    client = await dial(host, record)
    # In 11.50.3 install_from_local is a coroutine; without the await nothing is installed.
    await InstallationProxyService(lockdown=client).install_from_local(str(ipa))


async def dial_and_read_name(host, record):
    """The phone's DeviceName, read over a paired client; installs nothing."""
    client = await dial(host, record)
    # In 11.50.3 get_value is a coroutine. display_name is the product's marketing name, not DeviceName.
    name = await client.get_value(key="DeviceName")
    if not isinstance(name, str) or not name:
        raise NoDeviceName
    return name


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Install a signed .ipa onto the iPhone over the tailnet."
    )
    parser.add_argument("--host", required=True, help="the phone's tailnet address")
    parser.add_argument("--ipa", type=Path, help="the signed .ipa to install")
    parser.add_argument(
        "--check",
        action="store_true",
        help="read the phone's name over a paired session and install nothing",
    )
    args = parser.parse_args(argv)
    if args.check and args.ipa is not None:
        parser.error("--check takes no --ipa")
    if not args.check and args.ipa is None:
        parser.error("--ipa is required unless --check is given")

    if not args.check and not args.ipa.is_file():
        return fail(f"no .ipa at {args.ipa}")
    record = load_pair_record()
    if record is None:
        return fail(
            f"env {ENV_VAR} is unset or is not a base64 plist of a pair record dict (host {args.host})"
        )

    where = f"{args.host}:{LOCKDOWN_PORT}"
    try:
        if args.check:
            name = asyncio.run(dial_and_read_name(args.host, record))
        else:
            asyncio.run(dial_and_install(args.host, record, args.ipa))
    except NotPaired:
        return fail(f"{where} did not accept the pair record in env {ENV_VAR}")
    except NoDeviceName:
        return fail(f"{where} returned no DeviceName for the pair record in env {ENV_VAR}")
    except OSError as err:
        return fail(f"cannot reach {where} ({type(err).__name__})")
    # The library raises its own types, and its message may quote the record: print the type only.
    except Exception as err:  # noqa: BLE001
        action = "check" if args.check else "install"
        return fail(f"{action} on {where} failed ({type(err).__name__})")
    if args.check:
        print(f"phone_install: {where} is paired, DeviceName {name}")
        return 0
    print(f"phone_install: installed {args.ipa.name} on {args.host}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)

    utf8_streams.force_utf8_streams(errors="backslashreplace")  # a device name must not stop a print
    sys.exit(main())
