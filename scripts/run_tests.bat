@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)
echo Running Python test suite...
python -m pytest tests -v
if errorlevel 1 exit /b 1

echo.
echo Running Frontend production build...
cd /d "%~dp0..\frontend"
call npm run build
if errorlevel 1 exit /b 1

echo.
echo All automated tests and frontend build passed!
