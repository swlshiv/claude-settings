"""The one stand-in for the kernel32 reads of "is this pid running", so a Windows answer is judged on any platform.

    kernel = fake_kernel32.FakeKernel32(opened=False, error=87)
    with fake_kernel32.faked_windows(kernel):
        ...

`opened` False is a refused OpenProcess with the Windows error `error`; else the process has the exit code `exit_code`, and
`exit_read_fails` makes GetExitCodeProcess answer 0. As in ctypes, get_last_error reads the error only for a library loaded with
use_last_error=True. `asked` lists the pids OpenProcess was asked for. The calls are instance functions, so a caller may set
restype and argtypes on them."""
import contextlib
import ctypes
import ctypes.wintypes  # noqa: F401  loaded before os.name is faked
import os
import sys
from unittest import mock


class FakeKernel32:
    def __init__(self, opened, error=0, exit_code=0, exit_read_fails=False):
        self.keeps_error, self.last_error, self.asked = False, 0, []
        self.error = error

        def open_process(access, inherit, pid):
            self.asked.append(pid)
            if opened:
                return 88  # any nonzero handle
            if self.keeps_error:
                self.last_error = error
            return 0

        def get_exit_code(handle, code_ref):
            if exit_read_fails:
                return 0
            code_ref._obj.value = exit_code
            return 1

        def close_handle(handle):
            return 1

        self.OpenProcess, self.GetExitCodeProcess, self.CloseHandle = open_process, get_exit_code, close_handle

    def load(self, name, *args, use_last_error=False, **kwargs):
        self.keeps_error = use_last_error
        return self


@contextlib.contextmanager
def faked_windows(kernel):
    """This process reads as Windows, and kernel32 is `kernel`."""
    with mock.patch.object(os, "name", "nt"), \
            mock.patch.object(sys, "platform", "win32"), \
            mock.patch.object(ctypes, "WinDLL", kernel.load, create=True), \
            mock.patch.object(ctypes, "windll", mock.Mock(kernel32=kernel), create=True), \
            mock.patch.object(ctypes, "get_last_error", lambda: kernel.last_error, create=True), \
            mock.patch.object(ctypes, "GetLastError", lambda: kernel.error, create=True):
        yield kernel


@contextlib.contextmanager
def faked_posix(kill):
    """This process reads as POSIX, and os.kill is `kill`."""
    with mock.patch.object(os, "name", "posix"), \
            mock.patch.object(sys, "platform", "linux"), \
            mock.patch.object(os, "kill", kill):
        yield
