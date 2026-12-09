@echo off
rem Launches the High-Pass Filter desktop GUI.
cd /d "%~dp0"
python -c "import customtkinter, PIL" 2>nul
if errorlevel 1 (
    echo Missing GUI packages. Install them once with:
    echo     python -m pip install -r gui\requirements.txt
    pause
    exit /b 1
)
start "" pythonw gui\app.py
