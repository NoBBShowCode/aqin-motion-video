@echo off
setlocal
cd /d "%~dp0.."
set "PATH=%CD%\.venv\Scripts;%PATH%"
if exist "D:\soft\adnext\ADu Director\resources\resources\motion-toolchain\win32-x64\ffmpeg\bin\ffmpeg.exe" set "PATH=D:\soft\adnext\ADu Director\resources\resources\motion-toolchain\win32-x64\ffmpeg\bin;%PATH%"
".venv\Scripts\python.exe" -X utf8 -m aqin2.desktop %*
if errorlevel 1 pause
