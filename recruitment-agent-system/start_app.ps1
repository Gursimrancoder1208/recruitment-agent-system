Set-Location $PSScriptRoot
$crewaiAppData = Join-Path $PSScriptRoot ".crewai_appdata"
$crewaiDb = Join-Path $crewaiAppData "CrewAI\recruitment-agent-system"
New-Item -ItemType Directory -Force -Path $crewaiDb | Out-Null
$env:LOCALAPPDATA = $crewaiAppData
$env:APPDATA = $crewaiAppData
$env:CREWAI_STORAGE_DIR = "recruitment-agent-system"
$env:CREWAI_TRACING_ENABLED = "false"
$env:OTEL_SDK_DISABLED = "true"
foreach ($name in @("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy")) {
    $value = [Environment]::GetEnvironmentVariable($name, "Process")
    if ($value -and ($value.ToLower().Contains("127.0.0.1:9") -or $value.ToLower().Contains("localhost:9"))) {
        Remove-Item "Env:\$name" -ErrorAction SilentlyContinue
    }
}

if (-not (Test-Path ".\.venv-crewai\Scripts\python.exe")) {
    Write-Host "CrewAI virtual environment not found. Run this first:" -ForegroundColor Red
    Write-Host "py -3.12 -m venv .venv-crewai"
    Write-Host ".\.venv-crewai\Scripts\python.exe -m pip install -r requirements-crewai.txt"
    exit 1
}

Write-Host "Starting Recruitment Multi-Agent Assistant on http://localhost:8501" -ForegroundColor Green
Write-Host "Paste the OpenAI API key in the app sidebar after it opens."
& ".\.venv-crewai\Scripts\python.exe" -m streamlit run app.py --server.port 8501
