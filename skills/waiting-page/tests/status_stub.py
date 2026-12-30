"""The env and the call log of the stub build (stub_build/sitecustomize.py), shared by test_store_write.py and
test_export_page.py."""
import json
import os

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stub_build")

# The parts of a status file's `build` that only a live file fills, as page.html reads them: each list and its read time.
LIVE_DATA = {
    "live": {"read": "2026-11-20T09:00:00Z", "ledgerAt": "2026-11-20T08:55:00Z", "ledgerWhy": None, "laneWhy": None,
             "pulls": [{"number": 1, "title": "Open pull", "url": "https://github.com/acme/widgets/pull/1", "draft": False,
                        "branch": "lane/s-one", "act": "merge it", "owner": "owner", "ageHours": 2, "red": False}],
             "branches": [], "landedPulls": [{"number": 2, "title": "Merged pull", "merged": True,
                                              "mergedAt": "2026-11-20T07:00:00Z",
                                              "url": "https://github.com/acme/widgets/pull/2"}],
             "threads": None, "threadsWhy": "unknown (no thread list)"},
    "stalled": {"steps": [{"id": "s-one", "fix": "todo"}], "paused": [], "badPause": [],
                "items": [{"n": 7, "lane": "lane-gone"}]},
}


def env(base, log, mode=""):
    """`base` with the stub build in place of roadmap/build.py; each call's argv goes to `log`."""
    return dict(base, PYTHONPATH=os.pathsep.join(filter(None, [FOLDER, base.get("PYTHONPATH")])), STUB_BUILD_LOG=log,
                STUB_BUILD_MODE=mode)


def calls(log):
    """The argv of each stub build the script made."""
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]
