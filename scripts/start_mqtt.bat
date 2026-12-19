@echo off
cd /d "%~dp0.."
where mosquitto >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Mosquitto is not installed or not in PATH.
    echo Install Eclipse Mosquitto and add it to PATH, then re-run this script.
    exit /b 1
)
echo Starting local Mosquitto MQTT broker on port 1883 ...
mosquitto -c "mqtt\mosquitto.conf" -v
