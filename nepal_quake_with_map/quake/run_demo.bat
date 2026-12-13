@echo off
REM Windows: double-click this file (offline demo)
cd /d "%~dp0"
where py >nul 2>nul && (py -3 -m nepal_quake demo %* & goto :end)
where python >nul 2>nul && (python -m nepal_quake demo %* & goto :end)
echo Python 3.10+ was not found. Install it from https://www.python.org/downloads/ (tick "Add Python to PATH") and try again.
:end
pause
