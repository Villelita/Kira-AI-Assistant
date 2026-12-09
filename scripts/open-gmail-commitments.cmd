@echo off
setlocal
pushd "%~dp0.." || exit /b 1
echo Tareas de Gmail. Selecciona tu cuenta si Google abre el navegador.
".venv\Scripts\python.exe" -B -X utf8 -m src.assistant mail commitments --save
set "gmail_commitment_status=%ERRORLEVEL%"
popd
echo.
pause
exit /b %gmail_commitment_status%
