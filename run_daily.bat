@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0daily_cron_runner.py" %*
