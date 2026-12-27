@echo off
rem Windows launcher for mail. Same behaviour as bin\mail: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0mail" %*
