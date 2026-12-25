"""An installed copy (`~/.claude/installs/<id>`: hooks, lint and skills, with no docs, testing or CLAUDE.md) and a
pointer clone, for the cases of scripts that hand over to the clone. The one home of both fixtures: the cases of
test_test_pick_check.py and of lint/test_compliance_probes.py use it."""
import os
import shutil
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
# What the clone's stand-in prints and exits with, so a case sees that it ran and with which arguments.
STUB = 'import sys\nprint("CLONE %r" % (sys.argv[1:],))\nsys.exit(7)\n'
STUB_EXIT = 7


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data.encode("utf-8") if isinstance(data, str) else data)


def installed_copy(run_folder):
    folder = tempfile.mkdtemp(prefix="install-", dir=run_folder)
    for name in ("hooks", "lint", "skills"):
        shutil.copytree(os.path.join(REPO, name), os.path.join(folder, name),
                        ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def pointer_env(run_folder, script, pointer="good"):
    """The environment of a run of `script` (a path in the repo) from an installed copy. `pointer`: "good", a clone with
    a stand-in for `script`, its folder name holding a space; "none", no CLAUDE.md in the config dir; "unread", one that
    is not UTF-8."""
    home = tempfile.mkdtemp(prefix="home-", dir=run_folder)
    config = os.path.join(home, "config")
    clone = os.path.join(home, "the clone")
    os.makedirs(config)
    write(os.path.join(clone, "CLAUDE.md"), "# rules\n")
    write(os.path.join(clone, "docs", "children.txt"), "")
    write(os.path.join(clone, *script.split("/")), STUB)
    line = "@%s/CLAUDE.md\n" % clone.replace(os.sep, "/")
    if pointer == "good":
        write(os.path.join(config, "CLAUDE.md"), line)
    elif pointer == "unread":
        write(os.path.join(config, "CLAUDE.md"), b"\xff\xfe " + line.encode("utf-8"))
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(HOME=home, USERPROFILE=home, CLAUDE_CONFIG_DIR=config, PYTHONDONTWRITEBYTECODE="1")
    return env
