@echo off
title SweetHome

set ROOT=%~dp0
set BACKEND=%ROOT%backend
set FRONTEND=%ROOT%frontend
set VENV=%BACKEND%\venv

echo.
echo  SweetHome - Real Estate AI Platform (Phase 7)
echo  Starting...
echo.

:: --- Kill existing processes on ports 8001 and 5173 ---
echo [1/4] Clearing ports 8001 and 5173...
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8001 " ^| findstr LISTENING') do (
    if not "%%a"=="0" taskkill /F /PID %%a >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":5173 " ^| findstr LISTENING') do (
    if not "%%a"=="0" taskkill /F /PID %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul

:: --- Backend virtualenv setup ---
echo [2/4] Setting up backend...
if not exist "%VENV%\Scripts\activate.bat" (
    python -m venv "%VENV%"
    if errorlevel 1 (
        echo ERROR: Python not found.
        pause
        exit /b 1
    )
    call "%VENV%\Scripts\activate.bat"
    pip install -r "%BACKEND%\requirements.txt"
) else (
    call "%VENV%\Scripts\activate.bat"
    pip install -q -r "%BACKEND%\requirements.txt"
)

:: --- Frontend deps ---
echo [3/4] Checking frontend deps...
if not exist "%FRONTEND%\node_modules" (
    cd /d "%FRONTEND%"
    npm install
    if errorlevel 1 (
        echo ERROR: Node.js not found.
        pause
        exit /b 1
    )
)

:: --- Start backend ---
echo [4/4] Starting servers...
start "SweetHome-Backend" /min cmd /c "call "%VENV%\Scripts\activate.bat" && cd /d "%BACKEND%" && uvicorn main:app --host 127.0.0.1 --port 8001 --reload"

timeout /t 4 /nobreak >nul

:: --- Start frontend and open browser ---
cd /d "%FRONTEND%"
start "" "http://localhost:5173"
echo.
echo  Backend  : http://localhost:8001
echo  Frontend : http://localhost:5173
echo  API Docs : http://localhost:8001/docs
echo.
echo  Press Ctrl+C to stop.
echo.
npm run dev

pause
