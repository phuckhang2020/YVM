<#
.SYNOPSIS
  Cap nhat YVM: lay code moi nhat, build lai image (kem yt-dlp moi nhat) va khoi dong lai.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File C:\YVM\app\scripts\update.ps1
#>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

Write-Host "== Lay code moi nhat" -ForegroundColor Cyan
git pull --ff-only

Write-Host "== Build lai va khoi dong (co the mat vai phut)" -ForegroundColor Cyan
# --pull: lay ban Python/Node/Deno moi; pip trong Dockerfile luon cai yt-dlp moi nhat
docker compose build --pull
docker compose up -d

Write-Host "== Don image cu" -ForegroundColor Cyan
docker image prune -f | Out-Null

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
