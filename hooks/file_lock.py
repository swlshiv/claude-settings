"""The OS file acts that differ by system: a lock held for the life of a descriptor (flock on POSIX, a byte lock on
Windows), and a file replace that survives a reader on Windows (replace_file).

The system frees a lock when the process that holds it dies, so no pid file and no stale-lock sweep. Release is `os.close`.
On POSIX a child that inherits the descriptor (`pass_fds`) holds the lock too, until it closes it or ends; an explicit
unlock in any holder would drop it for all, so no caller unlocks. On Windows the lock belongs to the process that took
it: a child that inherits the handle does not keep it.
"""
import errno
import os
import stat
import time

REPLACE_RETRY_SECONDS = 0.02  # time-pinned-ok: the pause between two tries at a replace; it stops nothing


def try_lock(path):
    """The descriptor that holds the lock on `path`, or None when another holds it. The folder is made."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def wait_lock(path):
    """try_lock, waiting with no limit for the holder to end."""
    fd = try_lock(path)
    if fd is not None:
        return fd
    fd = os.open(path, os.O_CREAT | os.O_RDWR)
    if os.name != "nt":
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd
    import msvcrt
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            return fd
        except OSError as error:
            if error.errno != errno.EDEADLK:  # LK_LOCK tries for 10 s, then gives up with this one: ask again
                os.close(fd)
                raise


def _refuses_every_replace(path):
    """True when no wait ends a refused replace: `path` is a folder or a read-only file. A `path` that cannot be read,
    such as one deleted while another process still holds it, can still clear, so it is False."""
    try:
        mode = os.stat(path).st_mode
    except OSError:
        return False
    return stat.S_ISDIR(mode) or not mode & stat.S_IWRITE


def replace_file(temp, path, clock=None, sleep=None, give_up_at=None):
    """os.replace(temp, path), tried again while it raises PermissionError, then raised as it came.

    Windows: the replace fails while another process holds `path` open, so it is tried again. With no `give_up_at`
    the tries end after the silence window of a hook read (git_reads.READ_SILENCE_ROW of hooks/limits.json): a
    refusal that long is a hang (decision hang-stop). A folder at `path`, or a `path` that is not writable (the read-only
    attribute), refuses every try, so it raises at once.
    Elsewhere: a reader does not block a replace, so a PermissionError raises at once.
    A caller that sets `give_up_at`, a `clock()` time or math.inf, is retried until then on every system.
    """
    clock = clock or time.monotonic
    sleep = sleep or time.sleep
    while True:
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if give_up_at is None:
                if os.name != "nt":
                    raise
                if _refuses_every_replace(path):
                    raise
                import git_reads  # lazy: only a refused replace pays for these two
                import limits
                give_up_at = clock() + limits.limit(git_reads.READ_SILENCE_ROW) - REPLACE_RETRY_SECONDS
            if clock() >= give_up_at:
                raise
            sleep(REPLACE_RETRY_SECONDS)
