@echo off
rem Windows launcher for handoff-inherit. Same behaviour as bin\handoff-inherit: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0handoff-inherit" %*
