@echo off
REM Local Video Clipper - Smart Launcher
REM Auto-install dependencies if needed, then run application

echo ========================================
echo Local Video Clipper
echo ========================================
echo.

REM ===========================================
REM Step 1: Check Python
REM ===========================================
echo [1/4] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo.
    echo Please install Python 3.10+ from:
    echo https://www.python.org/downloads/
    echo.
    echo Make sure to check "Add Python to PATH" during installation!
    pause
    exit /b 1
)
python --version
echo OK!
echo.

REM ===========================================
REM Step 2: Check/Create Virtual Environment
REM ===========================================
echo [2/4] Checking virtual environment...
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
    echo Virtual environment created!
) else (
    echo Virtual environment found!
)
echo.

REM Activate virtual environment
call venv\Scripts\activate.bat

REM ===========================================
REM Step 3: Check/Install Python Dependencies
REM ===========================================
echo [3/4] Checking dependencies...
python -c "import PyQt5" >nul 2>&1
if %errorlevel% neq 0 (
    echo Dependencies not found. Installing...
    echo This may take 5-10 minutes on first run...
    echo.
    
    REM Upgrade pip first
    python -m pip install --upgrade pip setuptools wheel --quiet
    
    REM Install all dependencies
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo ERROR: Failed to install dependencies
        echo Please check your internet connection and try again
        pause
        exit /b 1
    )
    echo.
    echo Dependencies installed successfully!
) else (
    echo Dependencies already installed!
)
echo.

REM ===========================================
REM Step 4: Check FFmpeg
REM ===========================================
echo [4/4] Checking FFmpeg...

REM Check for portable FFmpeg in local folder first
if exist "ffmpeg\ffmpeg.exe" (
    set "PATH=%~dp0ffmpeg;%PATH%"
    echo Using portable FFmpeg from local folder
    echo OK!
    goto :run_app
)

REM Check if FFmpeg is in system PATH
where ffmpeg >nul 2>&1
if %errorlevel% equ 0 (
    echo FFmpeg found in system PATH
    echo OK!
    goto :run_app
)

REM FFmpeg not found - offer to install
echo.
echo ========================================
echo WARNING: FFmpeg Not Found!
echo ========================================
echo FFmpeg is required for video processing.
echo.
echo Options:
echo 1. Auto-install FFmpeg (Recommended - downloads ~80MB)
echo 2. Use portable FFmpeg in local folder
echo 3. Exit and install manually
echo.
set /p choice="Choose option (1, 2, or 3): "

if "%choice%"=="1" goto :install_ffmpeg
if "%choice%"=="2" goto :setup_portable
if "%choice%"=="3" goto :manual_install
goto :manual_install

REM ===========================================
REM Install FFmpeg to System
REM ===========================================
:install_ffmpeg
echo.
echo Installing FFmpeg to C:\ffmpeg...
echo.

REM Create temp directory
if not exist "temp" mkdir temp
cd temp

echo Downloading FFmpeg (essentials build ~80MB)...
echo This may take 2-5 minutes depending on your internet speed...
echo.

REM Download FFmpeg using PowerShell
powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile 'ffmpeg.zip'}"

if not exist "ffmpeg.zip" (
    echo ERROR: Failed to download FFmpeg
    echo.
    echo Please try option 2 (portable) or 3 (manual install)
    cd ..
    pause
    exit /b 1
)

echo Downloaded!
echo.
echo Extracting...
powershell -Command "Expand-Archive -Path 'ffmpeg.zip' -DestinationPath '.' -Force"

REM Find the extracted folder
for /d %%i in (ffmpeg-*) do set FFMPEG_FOLDER=%%i

if not defined FFMPEG_FOLDER (
    echo ERROR: Could not find extracted folder
    cd ..
    pause
    exit /b 1
)

REM Create C:\ffmpeg if not exists
if not exist "C:\ffmpeg" mkdir "C:\ffmpeg"

REM Move bin folder
echo Installing to C:\ffmpeg\bin...
xcopy "%FFMPEG_FOLDER%\bin\*" "C:\ffmpeg\bin\" /E /I /Y >nul

REM Add to User PATH
echo Adding to PATH...
powershell -Command "& {$path = [Environment]::GetEnvironmentVariable('Path', 'User'); if ($path -notlike '*C:\ffmpeg\bin*') { [Environment]::SetEnvironmentVariable('Path', $path + ';C:\ffmpeg\bin', 'User') }}"

REM Cleanup
echo Cleaning up...
cd ..
rmdir /s /q temp

echo.
echo ========================================
echo FFmpeg Installed Successfully!
echo ========================================
echo Location: C:\ffmpeg\bin
echo.
echo NOTE: PATH updated. Using FFmpeg now...
echo.

REM Refresh PATH for current session
set "PATH=%PATH%;C:\ffmpeg\bin"
goto :run_app

REM ===========================================
REM Setup Portable FFmpeg
REM ===========================================
:setup_portable
echo.
echo ========================================
echo Portable FFmpeg Setup
echo ========================================
echo.
echo Please download FFmpeg from:
echo https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
echo.
echo Then:
echo 1. Extract the zip file
echo 2. Create 'ffmpeg' folder in this directory
echo 3. Copy ffmpeg.exe, ffprobe.exe, ffplay.exe to 'ffmpeg' folder
echo.
echo After that, run start.bat again.
echo.
pause
exit /b 1

REM ===========================================
REM Manual Install Instructions
REM ===========================================
:manual_install
echo.
echo Please install FFmpeg manually:
echo.
echo Download from: https://www.gyan.dev/ffmpeg/builds/
echo Extract and add to system PATH
echo Or place binaries in 'ffmpeg' folder here
echo.
echo Then run start.bat again.
echo.
pause
exit /b 1

REM ===========================================
REM Run Application
REM ===========================================
:run_app
echo.
echo ========================================
echo Starting Local Video Clipper...
echo ========================================
echo.
python main.py

REM Keep window open if app closes
echo.
echo Application closed.
pause
