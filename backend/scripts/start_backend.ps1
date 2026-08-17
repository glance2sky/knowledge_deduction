$ErrorActionPreference = "Continue"

$backendDir = Split-Path -Parent $PSScriptRoot
$projectDir = Split-Path -Parent $backendDir
$envPath = Join-Path $backendDir ".env"
$logDir = Join-Path $projectDir "logs"
$logPath = Join-Path $logDir "backend.log"

New-Item -ItemType Directory -Force $logDir | Out-Null

if (Test-Path $envPath) {
    Get-Content $envPath | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
            return
        }
        $key, $value = $line.Split("=", 2)
        [Environment]::SetEnvironmentVariable($key.Trim(), $value.Trim(), "Process")
    }
}

Set-Location $backendDir
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 *> $logPath
