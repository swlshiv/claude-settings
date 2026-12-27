@echo off
rem Windows launcher for lane-start. Same behaviour as bin\lane-start: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0lane-start" %*
