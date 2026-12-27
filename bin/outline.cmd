@echo off
rem Windows launcher for outline. Same behaviour as bin\outline: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0outline" %*
