@echo off
rem Windows launcher for session-setup. Same behaviour as bin\session-setup: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0session-setup" %*
