#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python -m scripts.seed_demo
echo "Open http://127.0.0.1:8000"
echo "Background booking maintenance starts automatically with the API."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
