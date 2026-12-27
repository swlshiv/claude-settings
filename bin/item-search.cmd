@echo off
rem Windows launcher for item-search. Same behaviour as bin\item-search: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0item-search" %*
