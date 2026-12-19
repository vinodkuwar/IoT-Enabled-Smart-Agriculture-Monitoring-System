@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)
if "%BACKEND_HOST%"=="" set "BACKEND_HOST=127.0.0.1"
if "%BACKEND_PORT%"=="" set "BACKEND_PORT=8000"
echo Starting FastAPI backend at http://%BACKEND_HOST%:%BACKEND_PORT% ...
python -m uvicorn backend.main:app --host %BACKEND_HOST% --port %BACKEND_PORT% --reload
