#!/usr/bin/env bash
# Starts the app on Mac/Linux. Run ./setup.sh once before this.
cd "$(dirname "$0")"

[ -d venv ] || { echo "[ERROR] venv not found. Run ./setup.sh first."; exit 1; }
grep -q "your_groq_api_key_here" .env 2>/dev/null && \
  echo "[WARNING] .env still has the placeholder key. Paste your real GROQ_API_KEY into .env."

source venv/bin/activate
echo "Starting app... it will open at http://localhost:8501  (press Ctrl+C to stop)"
streamlit run app.py
