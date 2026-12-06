#!/usr/bin/env python3
"""Print a waiting page rebuilt and republished the way the writer does it, for page.test.mjs.

    python3 skills/waiting-page/tests/merged_page.py --page LIVE.html [--no-roadmap] [--data JSON] [--live JSON] [--github SLUG]

Builds the roadmap data block of a fixture roadmap repo (skills/roadmap/build.py --block), splices
it into LIVE.html (skills/waiting-page/splice.py) and prints the result. With --no-roadmap the repo
has no record branch, so the block holds ROADMAP_DATA = null. The block bakes the open count and the
work-in-progress rows, not the steps' text: a page that shows steps reads them from the database, which
a case seeds itself. With --data JSON the steps and meta docs are the ones the JSON names,
{"steps": {file stem: step}, "meta": {file stem: doc}}, in place of the built-in ones. With --github SLUG
the repo's GitHub name is the extras file's "github" key, so the build reads the cs-repo tags of a live file's
sessions without an origin (no network call). The fixture repo is the one in
skills/roadmap/test_build.py (make_repo). Its folder is this run's folder from lint/_test_temp.py,
removed before the script ends (decision test-temp-standard). A step that fails prints its stderr
and exits 1, so a missing builder or splice reads as that, not as a blank page.
"""
import argparse
import json
import os
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "skills" / "roadmap"))
sys.path.insert(1, str(ROOT / "lint"))
sys.path.insert(2, str(ROOT / "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import _test_temp  # noqa: E402
import test_build  # noqa: E402

# The default fixture's step and meta doc. The block keeps only the count of open steps; the text of a step is read
# from the database by a page that shows it.
BAKED_STEP = {"title": "Baked roadmap step zebra", "status": "active", "phase": "cleanup", "order": 0,
              "note": "n", "updatedAt": "2026-10-26T00:00:00Z"}
BAKED_PHASES = {"cleanup": {"metrics": [{"label": "Baked phase tile zebra", "value": "1 of 3"}]}}


def run(argv, what, ok=(0,)):
    done = _nowindow.run(argv, capture_output=True, text=True, encoding="utf-8")
    if done.returncode not in ok:
        sys.stderr.write("%s failed (exit %d): %s\n%s%s" % (what, done.returncode, " ".join(argv), done.stdout, done.stderr))
        raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True, help="the live page to splice the block into")
    ap.add_argument("--no-roadmap", action="store_true", help="a repo with no record branch")
    ap.add_argument("--live", help="the live-work file's text, as JSON: build.py --live reads it")
    ap.add_argument("--data", help='the steps and meta docs to bake, as JSON {"steps": {file stem: step}, "meta": {file stem: doc}}')
    ap.add_argument("--github", metavar="SLUG", help="the repo's GitHub name (owner/name), given by the extras file, not an origin")
    args = ap.parse_args()
    if args.data and args.no_roadmap:
        ap.error("--data replaces the built-in steps, so it cannot go with --no-roadmap")
    if args.github and args.no_roadmap:
        ap.error("--github names the roadmap repo, so it cannot go with --no-roadmap")
    folder = _test_temp.run_folder()
    try:
        if args.no_roadmap:
            repo = pathlib.Path(folder) / "repo"
            repo.mkdir()
            test_build.git(repo, "init", "-q", "-b", "main")
            (repo / "README.md").write_text("# r\n", encoding="utf-8")
            test_build.git(repo, "add", "-A")
            test_build.git(repo, "commit", "-q", "-m", "main")
        else:
            if args.data:
                fixture = json.loads(args.data)
                steps, meta = fixture.get("steps", {}), fixture.get("meta", {})
            else:
                steps = {"z1": BAKED_STEP}
                meta = {"phases": BAKED_PHASES}
            repo = test_build.make_repo(folder, steps=steps, meta=meta)
            test_build.git(repo, "checkout", "-q", "main")
            if args.github:
                # build.py reads the extras file's "github" key before it reads an origin, so no remote is set and nothing is fetched.
                extras = repo / ".claude" / "layout-extras.json"
                extras.parent.mkdir()
                extras.write_text(json.dumps({"roadmap": {"github": args.github}}), encoding="utf-8")
        block, merged = os.path.join(folder, "block.html"), os.path.join(folder, "merged.html")
        build = [sys.executable, str(ROOT / "skills" / "roadmap" / "build.py"), "--repo", str(repo), "--block", "--out", block]
        if args.live:
            live = os.path.join(folder, "live.json")
            with open(live, "w", encoding="utf-8") as f:
                f.write(args.live)
            build += ["--live", live]
        # Exit 1 is a red line (a stalled step): the build still wrote its block, which is what the page shows.
        run(build, "the roadmap build", ok=(0, 1) if args.live else (0,))
        run([sys.executable, str(ROOT / "skills" / "waiting-page" / "splice.py"), "--page", args.page,
             "--block", block, "--out", merged], "the splice")
        with open(merged, "rb") as f:
            sys.stdout.buffer.write(f.read())
    finally:
        shutil.rmtree(folder, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


if __name__ == "__main__":
    main()
