@echo off
rem Windows launcher for the merge tool. Same behaviour as bin\merge: it starts that shim and passes
rem every argument and the exit code through. README: "The `merge` command".
"%~dp0_py.cmd" "%~dp0merge" %*
