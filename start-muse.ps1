param([string]$Project = 'D:\muse-ai', [switch]$Native)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $Project
$previous = $env:RUNPOD_API_KEY
try {
    if (!(Test-Path server.py) -or !(Test-Path compose.yaml)) {
        throw 'Check the Muse project path.'
    }
    $secret = Read-Host 'RunPod API key' -AsSecureString
    $env:RUNPOD_API_KEY = [Net.NetworkCredential]::new('', $secret).Password.Trim()
    if (!$env:RUNPOD_API_KEY) { throw 'Empty API key.' }
    if ($Native) {
        $python = 'python'
        if (Test-Path '.venv\Scripts\python.exe') { $python = '.\.venv\Scripts\python.exe' }
        & $python -m uvicorn server:app --host 127.0.0.1 --port 3030
        if ($LASTEXITCODE) { throw 'Server startup failed.' }
    } else {
        docker compose up -d --force-recreate muse
        if ($LASTEXITCODE) { throw 'Docker Compose startup failed.' }
        docker compose exec -T muse python -c "import os,sys;sys.exit(0 if os.getenv('RUNPOD_API_KEY','').strip() else 1)"
        if ($LASTEXITCODE) { throw 'Could not verify key presence in container.' }
        Write-Host 'Key present in container. Open http://127.0.0.1:3030'
    }
} finally {
    $env:RUNPOD_API_KEY = $previous
    if ($secret) { $secret.Dispose() }
    Pop-Location
}
