@echo off
rem ARCOPY Studio: double-click this file to start the web page with ARCOPY behind it.
rem The page opens in the browser: build the project, press Run ARCOPY, and the results open in the same page.
rem Keep this window open while you work; close it (or press Ctrl+C) to stop ARCOPY.
rem It uses the Python of the conda environment "arcopy" (README.md, Install). Another Python: set ARCOPY_PYTHON
rem to its python.exe. Options are passed on, e.g.  "Start ARCOPY Studio.bat" --port 8800
setlocal EnableExtensions
title ARCOPY Studio
cd /d "%~dp0"

set "PY="
set "BASE="
set "ENVDIR="
if defined ARCOPY_PYTHON if exist "%ARCOPY_PYTHON%" set "PY=%ARCOPY_PYTHON%"
if defined PY goto run

rem the environment "arcopy": where conda says, then the usual places of Anaconda and Miniconda
for /f "delims=" %%B in ('conda info --base 2^>nul') do if exist "%%B\envs\arcopy\python.exe" set "BASE=%%B"
for %%B in ("%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%USERPROFILE%\.conda" "%LOCALAPPDATA%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\anaconda3" "%ProgramData%\miniconda3" "C:\anaconda3" "C:\miniconda3") do (
  if not defined BASE if exist "%%~B\envs\arcopy\python.exe" set "BASE=%%~B"
)
if not defined BASE goto notfound
set "ENVDIR=%BASE%\envs\arcopy"

rem "conda activate arcopy"; without conda's activate.bat, the environment's folders first in PATH
if not exist "%BASE%\Scripts\activate.bat" goto manual
call "%BASE%\Scripts\activate.bat" "%ENVDIR%"
goto found
:manual
set "PATH=%ENVDIR%;%ENVDIR%\Library\mingw-w64\bin;%ENVDIR%\Library\usr\bin;%ENVDIR%\Library\bin;%ENVDIR%\Scripts;%PATH%"
set "CONDA_PREFIX=%ENVDIR%"
:found
set "PY=%ENVDIR%\python.exe"

:run
echo.
echo  ARCOPY Studio is starting (Python: "%PY%").
echo  The page opens in your browser. Keep this window open while you work; close it to stop ARCOPY.
"%PY%" main.py --server %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo  ARCOPY Studio stopped with an error: read the lines above. Help: docs\troubleshooting.md
pause
exit /b 1

:notfound
echo.
echo  ARCOPY Studio: the Python environment "arcopy" was not found on this computer.
echo  Make it once, in the Anaconda Prompt, in this folder:
echo.
echo      conda create -n arcopy python=3.12
echo      conda activate arcopy
echo      pip install -r requirements.txt
echo.
echo  Then double-click "Start ARCOPY Studio" again. See README.md, Install.
echo  Another Python 3.12 with the packages: set ARCOPY_PYTHON to its python.exe.
echo.
pause
exit /b 1
