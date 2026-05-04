Set-Location $PSScriptRoot

$key = Read-Host "Paste OpenAI API key" -AsSecureString
$plainKey = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($key)
)
$env:PYTHONPATH = Join-Path $PSScriptRoot "src"
$env:OPENAI_API_KEY_TO_CHECK = $plainKey

try {
    & ".\.venv-crewai\Scripts\python.exe" -c @"
import os
from recruitment_agents.openai_runtime import normalize_openai_api_key, validate_openai_connection

key = normalize_openai_api_key(os.environ.get("OPENAI_API_KEY_TO_CHECK", ""))
validate_openai_connection(key, model="gpt-4.1-mini", timeout_seconds=25)
print("OpenAI connection OK")
"@
} catch {
    Write-Host "OpenAI connection failed:" -ForegroundColor Red
    Write-Host $_.Exception.Message
} finally {
    Remove-Item Env:\OPENAI_API_KEY_TO_CHECK -ErrorAction SilentlyContinue
}
