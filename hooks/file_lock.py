"""The one home of an OS file lock held for the life of a descriptor: flock on POSIX, a byte lock on Windows.

The system frees it when the process that holds it dies, so no pid file and no stale-lock sweep. Release is `os.close`.
On POSIX a child that inherits the descriptor (`pass_fds`) holds the lock too, until it closes it or ends; an explicit
unlock in any holder would drop it for all, so no caller unlocks. On Windows the lock belongs to the process that took
it: a child that inherits the handle does not keep it.
"""
import errno
import os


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
