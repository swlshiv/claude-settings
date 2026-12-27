@echo off
rem Windows launcher for ste-changed. Same behaviour as bin\ste-changed: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0ste-changed" %*
