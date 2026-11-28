@echo off
cd /d "%~dp0"

echo ============================================
echo   Safety-First AI - ISET Sfax 2026
echo   Civi-Tech Platform Runner
echo ============================================
echo.

:: Detect & activate virtual environment if present
set "VENV_CMD="
if exist "%~dp0venv\Scripts\activate.bat" (
    echo [INFO] Activating virtual environment: venv\
    call "%~dp0venv\Scripts\activate.bat"
    set "VENV_CMD=call "%~dp0venv\Scripts\activate.bat" && "
) else if exist "%~dp0.venv\Scripts\activate.bat" (
    echo [INFO] Activating virtual environment: .venv\
    call "%~dp0.venv\Scripts\activate.bat"
    set "VENV_CMD=call "%~dp0.venv\Scripts\activate.bat" && "
) else (
    echo [INFO] No venv found in venv\ or .venv\ - proceeding with system Python.
)

:: Ensure required folders exist
if not exist "data"                               mkdir "data"
if not exist "models"                             mkdir "models"
if not exist "outputs"                            mkdir "outputs"
if not exist "docs"                               mkdir "docs"
if not exist "notebooks"                          mkdir "notebooks"
if not exist "safety-first-ai\data"               mkdir "safety-first-ai\data"
if not exist "safety-first-ai\models"             mkdir "safety-first-ai\models"
if not exist "safety-first-ai\outputs"            mkdir "safety-first-ai\outputs"
if not exist "safety-first-ai\assets\screenshots" mkdir "safety-first-ai\assets\screenshots"

:: Ensure model & asset synchronization
if exist "models\xgboost_model.pkl" if not exist "safety-first-ai\models\xgboost_model.pkl" (
    copy "models\xgboost_model.pkl" "safety-first-ai\models\xgboost_model.pkl" > nul
)
if exist "outputs\shap_summary.png" if not exist "safety-first-ai\assets\shap_summary.png" (
    copy "outputs\shap_summary.png" "safety-first-ai\assets\shap_summary.png" > nul
)

:: Start smartwatch simulator in a separate window
echo.
echo [1/3] Starting smartwatch simulator in background...
start "Smartwatch Simulator" cmd /k "cd /d "%~dp0" && %VENV_CMD%python smartwatch_simulator.py --mode file"

:: Wait for simulator to initialize
echo Waiting for simulator to initialize...
timeout /t 3 /nobreak > nul

:: Move into the app folder so all relative paths resolve correctly
cd /d "%~dp0safety-first-ai"

:: Seed the database
echo.
echo [2/3] Initializing database...
python database\seed.py
if errorlevel 1 (
    echo.
    echo ERROR: Database seed failed. Check your Python dependencies:
    echo   pip install -r ..\requirements.txt
    pause
    exit /b 1
)

:: Launch Streamlit dashboard
echo.
echo [3/3] Starting Streamlit dashboard...
echo   Open your browser at: http://localhost:8501
echo   Demo Login: admin@safety.tn  /  demo1234
echo.
streamlit run app.py
if errorlevel 1 (
    echo.
    echo ERROR: Streamlit crashed. See error above.
    pause
)
