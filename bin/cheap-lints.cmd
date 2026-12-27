@echo off
rem Windows launcher for cheap-lints. Same behaviour as bin\cheap-lints: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0cheap-lints" %*
