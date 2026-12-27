@echo off
rem The one home of the Python pick for the launchers in bin\. It runs the script and arguments it is given.
rem Order: the first python on PATH that is not under WindowsApps, then py -3, then the WindowsApps python.
rem The WindowsApps alias exits 9009 when no Store python is installed. A working Store python still runs, last.
rem A launcher starts this file without `call`: `call` would double ^ and expand % again in the arguments.
rem Outside quotes cmd still reads each argument once more here, so quote an argument that holds ^ & | < or >.
rem Cost: one `where` piped to `findstr` per launch, and one more `where` when no python is found outside WindowsApps.
setlocal
set "CS_PY="
for /f "usebackq delims=" %%P in (`where python 2^>nul ^| findstr /v /i WindowsApps`) do if not defined CS_PY set "CS_PY=%%P"
if defined CS_PY goto usepython
set "CS_PY=python"
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3 %*
exit /b %errorlevel%
:usepython
"%CS_PY%" %*
exit /b %errorlevel%
