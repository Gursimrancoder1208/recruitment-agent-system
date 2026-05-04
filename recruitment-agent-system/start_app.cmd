@echo off
cd /d "%~dp0"
if not exist ".crewai_appdata\CrewAI\recruitment-agent-system" mkdir ".crewai_appdata\CrewAI\recruitment-agent-system"
set "LOCALAPPDATA=%~dp0.crewai_appdata"
set "APPDATA=%~dp0.crewai_appdata"
set "CREWAI_STORAGE_DIR=recruitment-agent-system"
set "CREWAI_TRACING_ENABLED=false"
set "OTEL_SDK_DISABLED=true"
if "%HTTP_PROXY%"=="http://127.0.0.1:9" set "HTTP_PROXY="
if "%HTTPS_PROXY%"=="http://127.0.0.1:9" set "HTTPS_PROXY="
if "%ALL_PROXY%"=="http://127.0.0.1:9" set "ALL_PROXY="
if "%http_proxy%"=="http://127.0.0.1:9" set "http_proxy="
if "%https_proxy%"=="http://127.0.0.1:9" set "https_proxy="
if "%all_proxy%"=="http://127.0.0.1:9" set "all_proxy="

if not exist ".venv-crewai\Scripts\python.exe" (
  echo CrewAI virtual environment not found. Run this first:
  echo py -3.12 -m venv .venv-crewai
  echo .\.venv-crewai\Scripts\python.exe -m pip install -r requirements-crewai.txt
  exit /b 1
)

echo Starting Recruitment Multi-Agent Assistant on http://localhost:8501
echo Paste the OpenAI API key in the app sidebar after it opens.
".venv-crewai\Scripts\python.exe" -m streamlit run app.py --server.port 8501
