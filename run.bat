@echo off
REM Personal AI Assistant - Launcher
setlocal

cd /d "%~dp0"

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] venv tidak ditemukan di "%~dp0venv".
    echo Buat dulu dengan: python -m venv venv ^&^& venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

call "venv\Scripts\activate.bat"

if not exist ".env" (
    echo [WARNING] File .env tidak ditemukan. OPENROUTER_API_KEY mungkin tidak ter-load.
)

set FLASK_APP=app.py
set FLASK_ENV=development
set FLASK_DEBUG=1

if not exist "database.db" (
    echo [INFO] database.db belum ada, menjalankan init-db...
    flask init-db
    if errorlevel 1 (
        echo [ERROR] Gagal init-db.
        pause
        exit /b 1
    )
)

echo.
echo ============================================
echo  Personal AI Assistant
echo  Buka di browser: http://127.0.0.1:5000
echo  Tekan CTRL+C untuk berhenti
echo ============================================
echo.

flask run --host=127.0.0.1 --port=5000

endlocal
pause
