@echo off
rem Windows launcher for handoff-inherit. Same behaviour as bin\handoff-inherit: it passes every argument and the exit code through.
where python >nul 2>nul
if errorlevel 1 goto usepy
python "%~dp0handoff-inherit" %*
exit /b %errorlevel%
:usepy
py -3 "%~dp0handoff-inherit" %*
exit /b %errorlevel%
