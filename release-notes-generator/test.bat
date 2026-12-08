@echo off
REM Runs the offline unit tests on Windows (no API key needed)
cd /d "%~dp0"
call venv\Scripts\activate.bat
python -m pytest tests -q
pause
