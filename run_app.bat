@echo off
rem Starts the High-Pass Filter GUI. On the first run it installs the Python packages the GUI needs.
cd /d "%~dp0"

set "PY="
python -c "import sys" >nul 2>&1 && (set "PY=python" & set "PYW=pythonw")
if not defined PY py -3 -c "import sys" >nul 2>&1 && (set "PY=py -3" & set "PYW=pyw -3")
if not defined PY (
    echo Python 3 was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup, then run this file again.
    pause
    exit /b 1
)

%PY% -c "import customtkinter, PIL" >nul 2>&1
if errorlevel 1 (
    echo Installing the GUI packages, first run only...
    %PY% -m pip install -r gui\requirements.txt
    %PY% -c "import customtkinter, PIL" >nul 2>&1
    if errorlevel 1 (
        echo Could not install the packages. Check the error above, then run:
        echo     %PY% -m pip install -r gui\requirements.txt
        pause
        exit /b 1
    )
)

start "" %PYW% gui\app.py
