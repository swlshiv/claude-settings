@echo off
rem Windows launcher for item-search. Same behaviour as bin\item-search: it passes every argument and the exit code through.
where python >nul 2>nul
if errorlevel 1 goto usepy
python "%~dp0item-search" %*
exit /b %errorlevel%
:usepy
py -3 "%~dp0item-search" %*
exit /b %errorlevel%
