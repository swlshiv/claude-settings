"""A clone with `filter: blob:none`, as a CI checkout makes it, and the one rule for a read of an old file that fails on it."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)


def _git(repo, *args):
    return _nowindow.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8", errors="replace")


def blobless_clone(origin, dest):
    """Clone `origin` into `dest` with `filter: blob:none`: every commit and tree, and the old files only when a read asks."""
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        _git(origin, "config", key, "true").check_returncode()
    _nowindow.run(["git", "clone", "-q", "--filter=blob:none", pathlib.Path(origin).as_uri(), str(dest)],
                   check=True, capture_output=True)


def cut_origin(clone):
    """Make each later fetch of an old file fail, as a rate limit or an outage does."""
    _git(clone, "remote", "set-url", "origin", pathlib.Path(clone, "no-such-origin").as_uri()).check_returncode()


def skip_or_fail(case, repo, rev, path, error):
    """For a read of `path` at `rev` that failed: skip when `repo` lacks the commit (a shallow clone), and fail when it holds it,
    so a failed lazy fetch never passes as a skip."""
    if _git(repo, "cat-file", "-e", rev + "^{commit}").returncode:
        case.skipTest("%s is not a commit of this checkout, so %s cannot be read there: %s" % (rev, path, error))
    case.fail("%s at %s cannot be read, though the commit is here: %s. On a checkout with filter: blob:none git fetches old files "
              "from GitHub, so this may be a failed fetch." % (path, rev, error))
