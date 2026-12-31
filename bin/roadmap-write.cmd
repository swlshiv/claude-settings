@echo off
rem Windows launcher for roadmap-write. Same behaviour as bin\roadmap-write: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0roadmap-write" %*
