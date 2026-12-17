@echo off
rem 切换到项目根目录，并将临时文件保留在项目内。
cd /d "%~dp0..\.."
set TEMP=%CD%\tmp
set TMP=%TEMP%
if not exist tmp mkdir tmp
python -B -m mshd %*
if errorlevel 1 pause
