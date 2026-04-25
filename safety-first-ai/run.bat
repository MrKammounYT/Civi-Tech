@echo off
cd /d "%~dp0"

echo ============================================
echo   Safety-First AI -- ISET Sfax 2026
echo ============================================
echo.

:: Create required folders
if not exist "data"              mkdir data
if not exist "assets\screenshots" mkdir assets\screenshots
if not exist "models"            mkdir models

:: Seed database (safe to run multiple times -- only reseeds if needed)
echo [1/2] Initializing database...
python database\seed.py
if errorlevel 1 (
    echo ERROR: seed failed. Make sure dependencies are installed:
    echo   pip install -r requirements.txt
    pause
    exit /b 1
)

echo.
echo [2/2] Starting Streamlit dashboard...
echo   Open your browser at http://localhost:8501
echo   Login: admin@safety.tn  /  demo1234
echo.
streamlit run app.py
