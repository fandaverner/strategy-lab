@echo off
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python -m lab nightly >> results\nightly.log 2>&1
