@echo off
rem A Wi-Fi Terkep inditasa dupla kattintassal (a program mappajabol).
cd /d "%~dp0"
python main.py
if errorlevel 1 pause
