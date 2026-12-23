@echo off
rem Windows launcher for session-setup. Same behaviour as bin\session-setup: it passes every argument and the exit code through.
where python >nul 2>nul
if errorlevel 1 goto usepy
python "%~dp0session-setup" %*
exit /b %errorlevel%
:usepy
py -3 "%~dp0session-setup" %*
exit /b %errorlevel%
