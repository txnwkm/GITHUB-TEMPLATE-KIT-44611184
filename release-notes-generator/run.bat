@echo off
REM Starts the app on Windows. Run setup.bat once before this.
cd /d "%~dp0"

if not exist venv (
    echo [ERROR] venv not found. Run setup.bat first.
    pause
    exit /b 1
)

findstr /c:"your_groq_api_key_here" .env >nul 2>nul
if not errorlevel 1 (
    echo [WARNING] .env still has the placeholder key. Paste your real GROQ_API_KEY into .env.
)

call venv\Scripts\activate.bat
echo Starting app... it will open at http://localhost:8501  (press Ctrl+C to stop)
streamlit run app.py
pause
