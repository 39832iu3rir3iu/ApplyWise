
@echo off
title ApplyWise Scheduler

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Error: Project virtual environment not found.
    echo Please create or configure the virtual environment first.
    pause
    exit /b 1
)

if not exist "scheduler_runner.py" (
    echo Error: scheduler_runner.py not found in project root.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" scheduler_runner.py

pause
