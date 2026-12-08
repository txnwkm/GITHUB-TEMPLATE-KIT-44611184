#!/usr/bin/env bash
# One-time setup for Mac/Linux: creates venv, installs Streamlit, Groq, pandas, python-dotenv, pytest
set -e
cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
else
  echo "[ERROR] Python is not installed. Download it from https://www.python.org/downloads/"
  exit 1
fi

echo "=== Python found ==="; $PY --version

[ -d venv ] || { echo "=== Creating virtual environment ==="; $PY -m venv venv; }

echo "=== Installing packages (this can take a few minutes) ==="
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "=== Created .env - open it and paste your GROQ_API_KEY ==="
fi

echo
echo "============================================"
echo " Setup complete!"
echo " 1. Open .env and paste your Groq API key"
echo " 2. Run:  ./run.sh"
echo "============================================"
