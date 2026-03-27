@echo off
chcp 65001 >nul
title SmartCam Launcher
cd /d "%~dp0"

echo.
echo  ==========================================
echo   SmartCam Server Launcher
echo  ==========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found! Install from python.org
    pause & exit
)

if not exist "smartcam_server.py" (
    echo  [ERROR] smartcam_server.py not found in this folder!
    pause & exit
)

python -c "import cv2" >nul 2>&1
if errorlevel 1 (
    echo  [INFO] Installing opencv-python...
    pip install opencv-python
)

echo  [INFO] Starting SmartCam server on port 8765...
start "SmartCam Server" cmd /k "chcp 65001 >nul && cd /d %~dp0 && python smartcam_server.py"

echo  [INFO] Waiting for server to start...
timeout /t 5 /nobreak >nul

where ngrok >nul 2>&1
if errorlevel 1 (
    if exist "ngrok.exe" (
        echo  [INFO] Starting ngrok from current folder...
        start "ngrok Tunnel" cmd /k "cd /d %~dp0 && ngrok.exe http 8765"
    ) else (
        echo.
        echo  [WARN] ngrok not found!
        echo  Download ngrok.exe from ngrok.com and put it in this folder.
        echo.
        echo  Server running at: http://localhost:8765/snapshot
        echo  Start ngrok manually: ngrok http 8765
        echo.
        pause & exit
    )
) else (
    echo  [INFO] Starting ngrok...
    start "ngrok Tunnel" cmd /k "ngrok http 8765"
)

timeout /t 3 /nobreak >nul

echo.
echo  ==========================================
echo   All services started!
echo  ==========================================
echo.
echo   Snapshot : http://localhost:8765/snapshot
echo   Stream   : http://localhost:8765/mjpeg
echo   Status   : http://localhost:8765/status
echo.
echo   Check the "ngrok Tunnel" window for your URL
echo   Copy https://xxxx.ngrok-free.app
echo   Paste it as Snapshot URL in SmartCam settings
echo.
pause
