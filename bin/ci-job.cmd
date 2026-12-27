@echo off
rem Windows launcher for ci-job. Same behaviour as bin\ci-job: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0ci-job" %*
