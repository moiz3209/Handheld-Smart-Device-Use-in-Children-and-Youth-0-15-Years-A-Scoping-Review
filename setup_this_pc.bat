@echo off
setlocal EnableExtensions

set "REPO_DIR=%~dp0"
if "%REPO_DIR:~-1%"=="\" set "REPO_DIR=%REPO_DIR:~0,-1%"
set "VENV_DIR=C:\.venvs\handheld-scoping-review"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "VENV_PYW=%VENV_DIR%\Scripts\pythonw.exe"
set "STARTUP_VBS=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\HandheldReviewWatcher.vbs"

echo ============================================================================
echo  Handheld Smart-Device Scoping Review - Zero-Admin PC Setup
echo  Repo: %REPO_DIR%
echo  Venv: %VENV_DIR%
echo ============================================================================

if not exist "C:\.venvs" mkdir "C:\.venvs"

if not exist "%VENV_PY%" (
    echo [1/4] Creating Python virtual environment at %VENV_DIR%...
    set "BASE_PY="
    for /f "delims=" %%P in ('where python 2^>nul') do (
        echo %%P | findstr /I "WindowsApps" >nul
        if errorlevel 1 if not defined BASE_PY set "BASE_PY=%%P"
    )
    if not defined BASE_PY (
        for /f "delims=" %%P in ('dir /b /s "%LOCALAPPDATA%\Programs\Python\Python*\python.exe" 2^>nul') do (
            if not defined BASE_PY set "BASE_PY=%%P"
        )
    )
    if not defined BASE_PY (
        echo ERROR: Python 3.10+ not found. Please install Python 3.12 from python.org or winget.
        exit /b 1
    )
    "%BASE_PY%" -m venv "%VENV_DIR%"
    if errorlevel 1 exit /b 1
) else (
    echo [1/4] Virtual environment already exists at %VENV_DIR%.
)

echo [2/4] Installing pinned dependencies from requirements.txt...
"%VENV_PY%" -m pip install --upgrade pip --quiet
"%VENV_PY%" -m pip install -r "%REPO_DIR%\requirements.txt" --quiet
if errorlevel 1 (
    echo ERROR: Failed to install dependencies from requirements.txt.
    exit /b 1
)

echo [3/4] Creating Desktop shortcut "Drop Rayyan Exports Here"...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$lnkPath = Join-Path $desktop 'Drop Rayyan Exports Here.lnk'; " ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$sc = $ws.CreateShortcut($lnkPath); " ^
  "$sc.TargetPath = '%REPO_DIR%\_DROP_HERE'; " ^
  "$sc.WorkingDirectory = '%REPO_DIR%\_DROP_HERE'; " ^
  "$sc.Description = 'Drop Rayyan CSV/ZIP/RIS exports here for automatic routing and GitHub sync'; " ^
  "$sc.Save(); " ^
  "Write-Output ('Shortcut created: ' + $lnkPath)"
if errorlevel 1 exit /b 1

echo [4/4] Installing silent Startup watcher and launching background sync...
(
    echo Set WshShell = CreateObject^("WScript.Shell"^)
    echo WshShell.CurrentDirectory = "%REPO_DIR%"
    echo WshShell.Run """%VENV_PYW%"" ""%REPO_DIR%\scripts\auto_watch.py""", 0, False
) > "%STARTUP_VBS%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*auto_watch.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

wscript.exe "%STARTUP_VBS%"

echo.
echo Setup complete!
echo  - Desktop Shortcut : Drop Rayyan Exports Here -^> %REPO_DIR%\_DROP_HERE
echo  - Startup Launcher : %STARTUP_VBS%
echo  - Watcher Status   : Running silently in background (logs: scripts\watcher.log)
endlocal
