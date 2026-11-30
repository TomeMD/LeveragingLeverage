@echo off

:: Move to project directory, so the script works when launched from alternative locations
cd /d "%~dp0"

:: Create virtual environment (only the first time)
if not exist my_venv call python -m venv my_venv

:: Activate virtual environment
call my_venv\Scripts\activate.bat

:: Install requirements on virtual environment
call pip install -r requirements.txt

:: Add source directory to PYTHONPATH
set PYTHONPATH=%cd%;%PYTHONPATH%

:: Start application
streamlit run src\streamlit_app.py
