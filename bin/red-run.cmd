@echo off
rem Windows launcher for red-run. Same behaviour as bin\red-run: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0red-run" %*
