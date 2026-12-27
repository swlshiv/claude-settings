@echo off
rem Windows launcher for lease. Same behaviour as bin\lease: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0lease" %*
