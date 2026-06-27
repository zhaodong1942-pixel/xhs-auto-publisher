@echo off
setlocal

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "DRIVE_LETTER=%XHS_DRIVE_LETTER%"
if not defined DRIVE_LETTER set "DRIVE_LETTER=X:"
set "PYTHON=%DRIVE_LETTER%\.venv\Scripts\python.exe"
set "DEFAULT_ARGS=--publish-draft"
if not defined XHS_CHROME_PATH set "XHS_CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"

subst %DRIVE_LETTER% /D >nul 2>&1
subst %DRIVE_LETTER% "%PROJECT_DIR%"
if errorlevel 1 (
  echo Failed to map %PROJECT_DIR% to %DRIVE_LETTER%
  exit /b 1
)

pushd %DRIVE_LETTER%\
if errorlevel 1 (
  subst %DRIVE_LETTER% /D
  echo Failed to enter %DRIVE_LETTER%\
  exit /b 1
)

if not exist "%PYTHON%" (
  popd
  subst %DRIVE_LETTER% /D
  echo Missing virtualenv Python: %PYTHON%
  exit /b 1
)

if "%~1"=="" (
  call "%PYTHON%" src\main.py %DEFAULT_ARGS%
) else (
  call "%PYTHON%" src\main.py %*
)
set "EXIT_CODE=%ERRORLEVEL%"

popd
subst %DRIVE_LETTER% /D

exit /b %EXIT_CODE%
