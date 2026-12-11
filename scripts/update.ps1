<#
.SYNOPSIS
  Cap nhat YVM: lay code moi nhat, build lai image (kem yt-dlp moi nhat) va khoi dong lai.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File C:\YVM\app\scripts\update.ps1
#>

# git and docker print progress on stderr. In Windows PowerShell 5.1, "Stop" would turn that
# into a terminating error, so check exit codes instead.
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

function Run([string]$title, [scriptblock]$cmd) {
    Write-Host "== $title" -ForegroundColor Cyan
    & $cmd 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "LOI o buoc: $title (ma $LASTEXITCODE)" -ForegroundColor Red
        exit 1
    }
}

Run "Lay code moi nhat" { git pull --ff-only }
# --pull: newest Python/Node/Deno base images; pip in the Dockerfile always installs the newest yt-dlp
Run "Build lai image (co the mat vai phut)" { docker compose build --pull }
Run "Khoi dong lai" { docker compose up -d }
Run "Don image cu" { docker image prune -f }

Write-Host "== Kiem tra" -ForegroundColor Cyan
for ($i = 0; $i -lt 30; $i++) {
    try {
        $h = Invoke-RestMethod http://localhost:8080/api/v1/health -TimeoutSec 3
        if ($h.status -eq "ok") {
            Write-Host "YVM dang chay: app $($h.app_version), yt-dlp $($h.yt_dlp_version), deno $($h.tools.deno), DB $($h.database.revision)" -ForegroundColor Green
            exit 0
        }
    } catch { }
    Start-Sleep -Seconds 2
}
Write-Host "YVM chua tra loi sau 60 giay. Xem log: docker compose logs --tail 50 api" -ForegroundColor Red
exit 1
