@echo off
set ROOT=%~dp0..
cd /d "%ROOT%\frontend"
npm.cmd run dev -- --host 127.0.0.1 --port 5173
