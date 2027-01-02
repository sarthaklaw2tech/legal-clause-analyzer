@echo off
title Legal Compliance Checker for Contracts and Agreements
cd /d "%~dp0"
if not exist start.py (
  echo Unzip the whole folder first: right-click the ZIP file and choose Extract All.
  pause
  exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (python start.py) else (py -3 start.py)
if errorlevel 1 (
  echo.
  echo The checker did not start. If Python is missing, install it from
  echo https://www.python.org/downloads/ and tick "Add Python to PATH".
  pause
)
