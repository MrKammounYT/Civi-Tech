@echo off
cd /d "%~dp0"

echo ============================================
echo   Safety-First AI -- ISET Sfax 2026
echo ============================================
echo.

:: Detect & activate virtual environment if present
if exist "%~dp0..\venv\Scripts\activate.bat" (
    call "%~dp0..\venv\Scripts\activate.bat"
) else if exist "%~dp0..\.venv\Scripts\activate.bat" (
    call "%~dp0..\.venv\Scripts\activate.bat"
) else if exist "%~dp0venv\Scripts\activate.bat" (
    call "%~dp0venv\Scripts\activate.bat"
)

:: Create required folders
if not exist "data"               mkdir data
if not exist "assets\screenshots" mkdir assets\screenshots
if not exist "models"             mkdir models
if not exist "outputs"            mkdir outputs

:: Ensure model & asset synchronization from root if available
if exist "..\models\xgboost_model.pkl" if not exist "models\xgboost_model.pkl" (
    copy "..\models\xgboost_model.pkl" "models\xgboost_model.pkl" > nul
)
if exist "..\outputs\shap_summary.png" if not exist "assets\shap_summary.png" (
    copy "..\outputs\shap_summary.png" "assets\shap_summary.png" > nul
)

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
