@echo off
rem Windows launcher for brief. Same behaviour as bin\brief: it passes every argument and the exit code through.
rem The first python on PATH that is not under WindowsApps runs it: the WindowsApps alias exits 9009 when no Store python is installed.
rem With none left, py -3 runs it.
set "BRIEF_PY="
for /f "usebackq delims=" %%P in (`where python 2^>nul ^| findstr /v /i WindowsApps`) do if not defined BRIEF_PY set "BRIEF_PY=%%P"
if defined BRIEF_PY goto usepython
py -3 "%~dp0brief" %*
exit /b %errorlevel%
:usepython
"%BRIEF_PY%" "%~dp0brief" %*
exit /b %errorlevel%
