@echo off
REM Geo Smoosher - Windows Launcher

cd /d "%~dp0"

echo ========================================
echo   Geo Smoosher - Starting...
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [X] Python is not installed!
    echo Please install Python 3 from https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

REM Check if dependencies are installed
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo [*] Installing dependencies (one-time setup)...
    echo This may take a few minutes...
    echo.
    pip install -r requirements.txt
    echo.
)

REM Start the server
echo [*] Starting Geo Smoosher...
echo [*] Browser will open automatically
echo.
echo [!] To stop: Close this window or press Ctrl+C
echo ========================================
echo.

python app.py
