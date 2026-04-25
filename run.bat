@echo off
cd /d "%~dp0"

echo ============================================
echo   Safety-First AI - ISET Sfax 2026
echo ============================================
echo.

:: Activate virtual environment
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Could not activate venv. Make sure it exists at venv\
    pause
    exit /b 1
)

:: Create required folders
if not exist "data"                               mkdir data
if not exist "safety-first-ai\assets\screenshots" mkdir safety-first-ai\assets\screenshots
if not exist "safety-first-ai\models"             mkdir safety-first-ai\models
if not exist "safety-first-ai\outputs"            mkdir safety-first-ai\outputs

:: Start smartwatch simulator in a separate window (also uses activated venv)
echo [1/3] Starting smartwatch simulator...
start "Smartwatch Simulator" cmd /k "cd /d "%~dp0" && call venv\Scripts\activate.bat && python "smartwatch_simulator (1).py" --mode file"

:: Wait for simulator to initialize
echo Waiting for simulator to initialize...
timeout /t 3 /nobreak > nul

:: Move into the app folder so all relative paths resolve correctly
cd /d "%~dp0safety-first-ai"

:: Seed the database
echo [2/3] Initializing database...
python database\seed.py
if errorlevel 1 (
    echo.
    echo ERROR: Database seed failed. See error above.
    pause
    exit /b 1
)

:: Launch Streamlit dashboard
echo.
echo [3/3] Starting Streamlit dashboard...
echo   Open your browser at http://localhost:8501
echo   Login: admin@safety.tn  /  demo1234
echo.
streamlit run app.py
if errorlevel 1 (
    echo.
    echo ERROR: Streamlit crashed. See error above.
    pause
)
