"""Write the file build.py --live reads: the open pull requests and the merge tool's ledger.

    merge --reviewed --json > <ledger file>
    python3 ~/.claude/skills/roadmap/live_file.py --repo <checkout> --ledger <ledger file> --out <live file>

The file holds `readAt` (taken before the pulls read), `pulls` (build.open_pulls_rest) and `ledger` (the ledger file, whole),
and no other key. A failed read or a bad ledger prints why, exits 1 and leaves an existing file as it was.
Cost: build's record-branch fetch and N // 100 + 1 GitHub reads for N open pulls, one file written per run.
"""
import argparse
import datetime
import json
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build  # noqa: E402  the one reader of the open pulls, the repo's GitHub name and the ledger's shape
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py, on the path build set)


def fail(why):
    print("%s. No file was written." % why, file=sys.stderr)
    raise SystemExit(1)


def read_ledger(path):
    try:
        ledger = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        fail("The ledger file %s cannot be read: %s" % (path, err))
    why = build.ledger_read(ledger)[2]
    if why:
        fail("The ledger file %s is not usable: %s" % (path, why))
    return ledger


def write_whole(out, text):
    """Replace `out` with `text` in one step, through a temp file beside it."""
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=out.parent, prefix=out.name + ".",
                                         delete=False) as handle:
            temp = handle.name
            handle.write(text)
        os.replace(temp, out)
    except OSError as err:
        if temp:
            pathlib.Path(temp).unlink(missing_ok=True)
        fail("%s cannot be written: %s" % (out, err))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the file build.py --live reads.")
    ap.add_argument("--repo", required=True, help="the checkout whose open pull requests are read")
    ap.add_argument("--ledger", required=True, help="the whole output of `merge --reviewed --json`")
    ap.add_argument("--out", required=True, help="the file to write")
    args = ap.parse_args(argv)
    ledger = read_ledger(args.ledger)
    repo = pathlib.Path(args.repo).resolve()
    source, _ = build.record_source(repo, build.default_record_branch(repo), fetch=True)
    extra, _ = build.extras(repo, source)
    read_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    rows, why = build.open_pulls_rest(build.github_slug(repo, extra))
    if why:
        fail(why)
    # head_repo and updated_at serve the build's stale-draft row only, and updated_at is not JSON.
    pulls = [{k: v for k, v in row.items() if k not in ("head_repo", "updated_at")} for row in rows]
    write_whole(pathlib.Path(args.out), json.dumps({"readAt": read_at, "pulls": pulls, "ledger": ledger}))


if __name__ == "__main__":
    utf8_streams.force_utf8_streams("replace")
    main()
