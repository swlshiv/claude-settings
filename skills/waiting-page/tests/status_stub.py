"""The env and the call log of the stub build (stub_build/sitecustomize.py), shared by test_store_write.py and
test_export_page.py."""
import json
import os

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stub_build")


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
