@echo off
cd /d "%~dp0"

echo ============================================
echo   Safety-First AI - ISET Sfax 2026
echo ============================================
echo.

:: Create data folder if it doesn't exist
if not exist "data" mkdir data

:: Start smartwatch simulator in a separate window
echo [1/2] Starting smartwatch simulator...
start "Smartwatch Simulator" venv\Scripts\python.exe "smartwatch_simulator (1).py" --mode file

:: Wait for simulator to create the first live_data.json
echo Waiting for simulator to initialize...
timeout /t 3 /nobreak > nul

:: Launch Streamlit dashboard in this window
echo [2/2] Starting Streamlit dashboard...
echo.
venv\Scripts\streamlit.exe run app.py
