@echo off
cd /d "%~dp0"
python etl_pipeline.py >> console_output.txt 2>&1