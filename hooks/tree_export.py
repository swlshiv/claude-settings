"""The one home of the export of a commit's tree (`git archive` read as a tar stream) into a folder.

bin/ci-job pins a tree at an action's sha, and bin/red-run copies an old commit for a red run. Both call
export_tree, so the rule for what an export leaves out lives once.
"""
import os
import shutil
import subprocess
import tarfile

import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)

MANIFEST = ".tree-export-paths"  # the file at the copy root that lists the archived paths: the copy has no .git to list them (testing/tracked_tree.py reads it)


def _real(path):
    """The real path of `path`. On Windows, realpath follows a symlink but keeps the 8.3 short names (C:\\Users\\SHIVAM~1) of the path it
    joins the link's target to; a second pass has no link left to follow and expands them, so one folder gets one spelling."""
    return os.path.realpath(os.path.realpath(path))


def _inside(root, path):
    """True when the real path of `path` lies in the real folder `root` (or is it)."""
    root = _real(root)
    return os.path.commonpath([root, _real(path)]) == root


def manifest_add(dest, paths):
    """Append the repo-relative `paths` (files, "/"-separated) to MANIFEST in the copy `dest`. Rows already there stay, and a path already listed is not written twice."""
    manifest = os.path.join(dest, MANIFEST)
    with open(manifest, encoding="utf-8", newline="") as handle:
        have = [line for line in handle.read().split("\n") if line]
    new = []
    for path in paths:
        if "\n" in path:
            raise ValueError("a path with a newline cannot be listed in %s: %r" % (MANIFEST, path))
        if path not in have and path not in new:
            new.append(path)
    with open(manifest, "a", encoding="utf-8", newline="\n") as handle:
        handle.writelines(path + "\n" for path in new)


def link_dir(target, link):
    """Make `link` a link to the folder `target`, with no copy. A symlink first; on Windows without the symlink right, a junction (needs no right).
    Raises OSError when neither can be made. The caller removes it with unlink_dir, never with a recursive delete."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        import _winapi
        _winapi.CreateJunction(target, link)  # the source comes first: `link` points at `target`


def is_link(path):
    """True when `path` is a link that link_dir can make: a symlink, or a Windows junction (no islink on older Pythons, but it carries a reparse tag).
    A path that is missing is no link. A real folder is no link."""
    if os.path.islink(path):
        return True
    try:
        return bool(getattr(os.lstat(path), "st_reparse_tag", 0))
    except (OSError, ValueError):  # ValueError: a path with a NUL byte; a guard that calls this must not raise
        return False


def unlink_dir(link):
    """Remove the link `link` made by link_dir, and nothing it points at. A symlink is unlinked; a junction takes rmdir, which removes only the
    reparse point. Returns True when `link` is gone. A real folder is never removed: os.rmdir refuses a non-empty one, and an empty one is not a link."""
    if not os.path.lexists(link):
        return True
    try:
        if is_link(link):
            (os.unlink if os.path.islink(link) else os.rmdir)(link)
    except OSError:
        pass
    return not os.path.lexists(link)


ARCHIVE_CONFIG = (("core.autocrlf", "false"), ("core.eol", "lf"))  # keep the export byte-for-byte what the commit holds


def _archive_env():
    """The environment of the one `git archive` call: this process's own, plus ARCHIVE_CONFIG appended after any GIT_CONFIG_COUNT pairs already set.
    On Windows, core.autocrlf=true (Git for Windows' default) makes git archive write CRLF into text files, as a checkout would. A .gitattributes
    eol rule still applies, as on Linux. The settings go by environment (git 2.31 or newer), not `-c`, so argv stays the plain `git archive ...`
    that a caller's stand-in git matches on its first argument. A later pair wins, so these two win over a same-named earlier one."""
    env = dict(os.environ)
    try:
        count = int(env.get("GIT_CONFIG_COUNT") or 0)
    except ValueError:
        count = 0  # git itself refuses a bad count, so there are no usable pairs to keep
    for key, value in ARCHIVE_CONFIG:
        env["GIT_CONFIG_KEY_%d" % count] = key
        env["GIT_CONFIG_VALUE_%d" % count] = value
        count += 1
    env["GIT_CONFIG_COUNT"] = str(count)
    return env


def export_tree(src, sha, dest):
    """Extract `git archive <sha>` of the repo at `src` into the existing folder `dest`. -> None when it worked, else the reason it did not.
    A tracked symlink is extracted as a symlink with its tracked text as the target. A host that refuses os.symlink gets a copy of the
    target's file or folder at the link's path instead; the target may come later in the stream, so those copies wait until it is read.
    A link whose real path leaves `dest` (the target alone looks safe, but a chain of links reaches out) fails the export: each is
    removed and the reason names it. On success the export also writes MANIFEST at the root of `dest`: each archived file and symlink path,
    one per line, read from the same archive stream (no second git call). A partial export may be left in `dest`: the caller removes the folder either way."""
    made = []  # the symlinks os.symlink made
    deferred = []  # symlink members whose os.symlink was refused
    paths = []  # the repo path of each archived file and symlink, for MANIFEST
    has_filter = hasattr(tarfile, "data_filter")
    extract_args = {"filter": "data"} if has_filter else {}
    try:
        with _nowindow.Popen(["git", "archive", "--format=tar", sha], cwd=src, env=_archive_env(),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc, tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
            for member in tar:  # the stream is read once; a member is extracted as it passes
                if member.isfile() or member.issym():
                    if "\n" in member.name:  # MANIFEST holds one path per line, so this path would split into two rows
                        return "a path with a newline cannot be listed in %s: %r" % (MANIFEST, member.name)
                    paths.append(member.name)
                if not member.issym():
                    tar.extract(member, dest, **extract_args)
                    continue
                # tar.extract would fall back to copying the target when os.symlink fails, and that seeks back in a stream
                if has_filter:
                    tarfile.data_filter(member, dest)  # an early refusal of an absolute or lexically outside target; the real-path check below is the one that holds
                link = os.path.join(dest, member.name)
                os.makedirs(os.path.dirname(link), exist_ok=True)
                try:
                    # Windows follows a link target only when it is spelled with backslashes; "../x" reads back as Invalid argument
                    os.symlink(member.linkname.replace("/", os.sep), link)
                    made.append(member)
                except OSError:
                    deferred.append(member)
            # tarfile stops at the end-of-archive block and leaves the record's padding unread; closing the pipe on it makes git die of SIGPIPE (exit 141)
            while proc.stdout.read(1 << 16):
                pass
        if proc.returncode != 0:
            return "git archive exited %d" % proc.returncode
        escaping = [m.name for m in made if not _inside(dest, os.path.join(dest, m.name))]
        for name in escaping:
            os.remove(os.path.join(dest, name))
        if escaping:
            return "symlink leaves the export: %s" % ", ".join(escaping)
        for member in deferred:
            link = os.path.join(dest, member.name)
            target = os.path.join(os.path.dirname(link), member.linkname)
            if not _inside(dest, target):
                return "symlink leaves the export: %s" % member.name
            if os.path.isdir(target):
                if _inside(target, link):
                    return "symlink to a folder that holds it: %s" % member.name
                shutil.copytree(target, link, symlinks=True)
            else:
                shutil.copyfile(target, link)
        with open(os.path.join(dest, MANIFEST), "w", encoding="utf-8", newline="\n") as handle:
            handle.writelines(path + "\n" for path in paths)
        return None
    except (OSError, tarfile.TarError) as exc:
        return "%s: %s" % (type(exc).__name__, exc)
