@echo off
:: Set console window styling
title AI Trading Backtester Launcher
color 0B

echo ========================================================
echo             AI TRADING BACKTESTER SYSTEM LAUNCHER
echo ========================================================
echo.
echo [*] Initializing workspace environment...
cd /d "c:\Users\saini\.gemini\antigravity\scratch\filmorago_agent"

echo [*] Opening trading dashboard in default browser...
start http://localhost:8000

echo [*] Launching FastAPI backtester backend...
echo.
echo --------------------------------------------------------
echo NOTE: Leave this window open while using the backtester.
echo To close the application, close this window or press Ctrl+C.
echo --------------------------------------------------------
echo.

python app.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Failed to start backend. Ensure Python is installed and requirements are satisfied.
    pause
)
