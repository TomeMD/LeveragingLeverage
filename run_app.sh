#!/usr/bin/env bash
set -e

PROJECT_DIR=$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")

# Move to project directory, so the script works when launched from alternative locations
cd "${PROJECT_DIR}"

# Create virtual environment
if [ ! -d my_venv ]; then
    python3 -m venv my_venv
fi

# Activate virtual environment
source my_venv/bin/activate

# Install requirements on virtual environment
pip install -r requirements.txt

# Add source directory to PYTHONPATH
export PYTHONPATH="${PROJECT_DIR}:${PYTHONPATH}"

# Start application
streamlit run src/streamlit_app.py
