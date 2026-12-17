@echo off
rem 以脚本所在目录为工作目录，并让临时文件留在项目内。
cd /d "%~dp0"
set TEMP=%CD%\tmp
set TMP=%TEMP%
if not exist tmp mkdir tmp
python -B app.py %*
if errorlevel 1 pause
