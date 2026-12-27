@echo off
rem Windows launcher for brief. Same behaviour as bin\brief: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0brief" %*
