@echo off
rem Windows launcher for verdict. Same behaviour as bin\verdict: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0verdict" %*
