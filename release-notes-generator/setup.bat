@echo off
REM One-time setup for Windows: creates venv, installs Streamlit, Groq, pandas, python-dotenv, pytest
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    echo Download it from https://www.python.org/downloads/
    echo During install, TICK "Add python.exe to PATH", then run setup.bat again.
    pause
    exit /b 1
)

echo === Python found ===
python --version

if not exist venv (
    echo === Creating virtual environment ===
    python -m venv venv
)

echo === Installing packages (this can take a few minutes) ===
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Package install failed. Check your internet connection and try again.
    pause
    exit /b 1
)

if not exist .env (
    copy .env.example .env >nul
    echo === Created .env - open it and paste your GROQ_API_KEY ===
)

echo.
echo ============================================
echo  Setup complete!
echo  1. Open .env and paste your Groq API key
echo  2. Double-click run.bat to start the app
echo ============================================
pause
