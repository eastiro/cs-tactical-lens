@echo off
cd /d "%~dp0"
if not exist "web\dist\index.html" (
  echo Building frontend bundle...
  pushd web
  call npm run build
  popd
)
start "" http://localhost:8000
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
