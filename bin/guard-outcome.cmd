@echo off
rem Windows launcher for guard-outcome. Same behaviour as bin\guard-outcome: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0guard-outcome" %*
