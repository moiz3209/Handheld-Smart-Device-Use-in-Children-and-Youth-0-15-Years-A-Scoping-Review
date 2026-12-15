@echo off
setlocal
set "REPO_DIR=%~dp0"
if "%REPO_DIR:~-1%"=="\" set "REPO_DIR=%REPO_DIR:~0,-1%"
set "VENV_PY=C:\.venvs\handheld-scoping-review\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo Virtual environment not found at %VENV_PY%.
    echo Please run setup_this_pc.bat first.
    pause
    exit /b 1
)

echo Running full scoping review pipeline and GitHub sync...
"%VENV_PY%" "%REPO_DIR%\scripts\run_all.py"
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="0" (
    echo Sync and validation completed successfully.
) else (
    echo Pipeline finished with exit code %EXIT_CODE%. Check scripts\watcher.log for details.
)
pause
exit /b %EXIT_CODE%
