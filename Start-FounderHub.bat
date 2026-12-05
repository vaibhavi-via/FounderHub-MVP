@echo off
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%backend\.venv\Scripts\python.exe" (
  echo FounderHub's existing Python environment is missing.
  echo Keep this project at the same location or restore backend\.venv from your current project.
  pause
  exit /b 1
)
start "FounderHub Backend" cmd /k "cd /d ""%ROOT%backend"" && ""%ROOT%backend\.venv\Scripts\python.exe"" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
start "FounderHub Frontend" cmd /k "cd /d ""%ROOT%client\founderhub"" && npm run dev -- --host 127.0.0.1"
timeout /t 4 /nobreak >nul
start "" http://localhost:5173
endlocal
