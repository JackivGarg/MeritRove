@echo off
setlocal
echo ==============================================
echo        Starting The Interviewer Project
echo ==============================================

netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul
if errorlevel 1 (
  echo [1/2] Starting Backend API on port 8000...
  start "Interviewer Backend" cmd /k "cd /d ""%~dp0"" && venv\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --ws wsproto"
) else (
  echo [1/2] Backend API is already running on port 8000.
)

echo Waiting for backend API to become ready...
set /a backend_attempts=0
:wait_for_backend
curl.exe --fail --silent --output NUL --max-time 2 http://127.0.0.1:8000/openapi.json
if not errorlevel 1 goto backend_ready
set /a backend_attempts+=1
if %backend_attempts% GEQ 45 (
  echo Backend did not become ready. Check the Interviewer Backend window for the error.
  pause
  exit /b 1
)
timeout /t 2 /nobreak > nul
goto wait_for_backend
:backend_ready
echo Backend API is ready.

netstat -ano | findstr /R /C:":5173 .*LISTENING" >nul
if errorlevel 1 (
  echo [2/2] Starting Frontend UI on port 5173...
  start "Interviewer Frontend" cmd /k "cd /d ""%~dp0frontend"" && npm run dev"
) else (
  echo [2/2] Frontend UI is already running on port 5173.
)

echo.
echo Both servers are starting in separate windows!
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo.
echo You can close this window.
pause
endlocal
