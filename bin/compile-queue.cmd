@echo off
rem Windows launcher for compile-queue. Same behaviour as bin\compile-queue: it passes every argument and the exit code through.
"%~dp0_py.cmd" "%~dp0compile-queue" %*
