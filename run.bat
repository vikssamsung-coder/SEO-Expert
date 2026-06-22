@echo off
setlocal
cd /d "%~dp0"

REM ============================================================
REM  Bigul SEO Evaluator - Windows launcher (double-click me)
REM  Reads ANTHROPIC_API_KEY from your environment.
REM ============================================================

if "%ANTHROPIC_API_KEY%"=="" if not exist ".streamlit\secrets.toml" (
  echo.
  echo   [ERROR] No API key found.
  echo   Either set ANTHROPIC_API_KEY, OR create .streamlit\secrets.toml
  echo   in this folder ^(recommended - see DEPLOY.md^).
  echo.
  pause
  exit /b 1
)

REM --- create / reuse a local virtual environment ---
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment ^(first run only^)...
  python -m venv .venv
)
call ".venv\Scripts\activate.bat"

REM --- install dependencies (no-op once satisfied) ---
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python -m playwright install chromium

echo.
echo Starting Bigul SEO Evaluator... (a browser tab will open)
echo Press Ctrl+C in this window to stop.
echo.
python -m streamlit run app.py

pause
