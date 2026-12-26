@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" ( echo Run setup.bat first. & pause & exit /b 1 )
if not exist "frontend\node_modules" ( echo Run setup.bat first. & pause & exit /b 1 )
rem Uses its own database (backend\data\demo.db). Real accounts are never touched.
set "DATABASE_URL=sqlite:///./data/demo.db"
pushd backend
.venv\Scripts\python.exe manage.py seed-demo
popd
echo Starting the API on port 8010 and the app on http://localhost:5173. Close the two new windows to stop.
start "Musicly API" /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn main:app --port 8010"
start "Musicly app" /d "%~dp0frontend" cmd /k "npm run dev -- --open"
