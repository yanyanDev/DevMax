@echo off
rem Starts DevMax with sample data. Never connects to Supabase.
cd /d "%~dp0"
set DEVMAX_DEMO=1
set DJANGO_DEBUG=1

if not exist .venv\Scripts\python.exe (
  echo Setting up DevMax. This needs internet the first time.
  py -3 -m venv .venv || python -m venv .venv || goto :failed
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt || goto :failed
.venv\Scripts\python.exe manage.py migrate --verbosity 0 || goto :failed
.venv\Scripts\python.exe manage.py seed_demo || goto :failed

echo.
echo DevMax will open in your browser. If the page is not ready, refresh it.
echo Close this window to stop DevMax.
start "" http://127.0.0.1:8000/
.venv\Scripts\python.exe manage.py runserver
goto :eof

:failed
echo.
echo Setup stopped. Read the message above for the cause.
pause
