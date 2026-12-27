@echo off
rem Windows launcher for now-central. Same behaviour as bin\now-central: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0now-central" %*
