@echo off
rem Research Plus setup script for Windows
echo =========================================================
echo    Research Plus - Environment Setup Script (Windows)
echo =========================================================

rem Check if python is installed
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Error: python command could not be found. Please install Python 3.10+.
    pause
    exit /b 1
)

rem Create virtual environment if it doesn't exist
if not exist .venv (
    echo Creating virtual environment in .venv...
    python -m venv .venv
) else (
    echo Virtual environment (.venv) already exists.
)

rem Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat

rem Upgrade pip and install requirements
echo Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

rem Create local settings file if not exists
if not exist config\settings.yaml (
    echo Creating local configuration file: config\settings.yaml
    copy config\settings.yaml.example config\settings.yaml
    echo -^> Remember to customize config\settings.yaml with your own keys/folders!
) else (
    echo config\settings.yaml already exists. Keeping your existing configuration.
)

rem Create output and cache directories if not exist
if not exist output mkdir output
if not exist cache mkdir cache

echo =========================================================
echo Setup complete! To run the application:
echo   1. Activate virtual environment: .venv\Scripts\activate.bat
echo   2. Run the research agent:      python -m src.main --topic "Your Query"
echo   3. Run the tests:               python -m pytest
echo =========================================================
pause
