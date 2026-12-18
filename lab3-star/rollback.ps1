$ErrorActionPreference = "Stop"

$env:CATS_IMAGE = (Get-Content "$PSScriptRoot/working-image.txt").Trim()
Write-Host "Restoring image: $env:CATS_IMAGE"

$timer = [System.Diagnostics.Stopwatch]::StartNew()

docker compose -p cats-lab3-star -f "$PSScriptRoot/compose.yml" up -d --no-deps --pull never --wait --wait-timeout 120 backend

if ($LASTEXITCODE -ne 0) {
    throw "Rollback failed: backend did not become healthy."
}

curl.exe --fail --show-error --include --max-time 10 http://localhost:8001/api/cats

if ($LASTEXITCODE -ne 0) {
    throw "Rollback failed: API check failed."
}

$timer.Stop()
Write-Host ""
Write-Host ("Rollback completed in {0:F2} seconds" -f $timer.Elapsed.TotalSeconds)