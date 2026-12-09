@echo off
setlocal
pushd "%~dp0.." || exit /b 1
".venv\Scripts\python.exe" -B -X utf8 -m src.assistant.dashboard
set "assistant_dashboard_status=%ERRORLEVEL%"
popd
if not "%assistant_dashboard_status%"=="0" pause
exit /b %assistant_dashboard_status%
