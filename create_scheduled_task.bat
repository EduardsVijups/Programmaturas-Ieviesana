@echo off

set SCRIPT_DIR=%~dp0
set PYTHON_EXE=python.exe
set SCRIPT_NAME=daily_fetch.py
set TASK_NAME=DailyFuelPriceFetch
set TASK_DESC=Fetches E95 fuel prices from atvertiedati.lv API daily at 10:00 and updates the database

echo Creating scheduled task: %TASK_NAME%
echo Script: %SCRIPT_DIR%%SCRIPT_NAME%
echo.

REM Delete existing task if it exists
schtasks /Query /TN "%TASK_NAME%" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo Removing existing task...
    schtasks /Delete /TN "%TASK_NAME%" /F
)

REM Create the task
REM /SC DAILY        - Daily schedule
REM /ST 10:00        - Start time 10:00
REM /TR              - Task to run
REM /RL HIGHEST      - Run with highest privileges
REM /F               - Force create
schtasks /Create ^
    /TN "%TASK_NAME%" ^
    /SC DAILY ^
    /ST 10:00 ^
    /TR "\"%PYTHON_EXE\" \"%SCRIPT_DIR%%SCRIPT_NAME%\"" ^
    /RL HIGHEST ^
    /F ^
    /IT

if %ERRORLEVEL% EQU 0 (
    echo.
    echo Task created successfully!
    echo ----------------------------------
    echo Task Name: %TASK_NAME%
    echo Schedule: Daily at 10:00
    echo Command: %PYTHON_EXE% %SCRIPT_DIR%%SCRIPT_NAME%
    echo.
    echo To verify: schtasks /Query /TN "%TASK_NAME%" /V /FO LIST
    echo To run now: schtasks /Run /TN "%TASK_NAME%"
    echo To delete:  schtasks /Delete /TN "%TASK_NAME%" /F
) else (
    echo.
    echo ERROR: Failed to create task. Run as Administrator?
    exit /b 1
)

pause