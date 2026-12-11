<#
.SYNOPSIS
  Kiem tra thuc te YVM tren PC: tai 1 video that, tao ho so test, kiem tra phat va tua video.

.DESCRIPTION
  Can dang chay san:
    - API:    uvicorn app.main:app --host 0.0.0.0 --port 8080
    - Worker: python -m app.worker
  Chay duoc tren Windows PowerShell 5.1 va PowerShell 7.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\smoke-test.ps1 -Video "https://www.youtube.com/watch?v=XXXXXXXXXXX"

.EXAMPLE
  # Xoa danh muc va ho so test sau khi kiem tra (video giu lai)
  powershell -ExecutionPolicy Bypass -File scripts\smoke-test.ps1 -Video "..." -Cleanup
#>
param(
    [Parameter(Mandatory = $true)][string]$Video,
    [string]$BaseUrl = "http://localhost:8080",
    [string]$Password,
    [int]$TimeoutMinutes = 15,
    [switch]$Cleanup
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$Api = "$BaseUrl/api/v1"
$script:Failures = 0

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "  [OK]  $text" -ForegroundColor Green }
function Bad($text) { Write-Host "  [LOI] $text" -ForegroundColor Red; $script:Failures++ }
function Info($text) { Write-Host "        $text" }

function Invoke-Api {
    param([string]$Method = "GET", [string]$Path, $Body = $null, [string]$Token = $null)
    $headers = @{}
    if ($Token) { $headers["Authorization"] = "Bearer $Token" }
    $params = @{ Uri = "$Api$Path"; Method = $Method; Headers = $headers; UseBasicParsing = $true }
    if ($null -ne $Body) {
        $json = $Body | ConvertTo-Json -Depth 10 -Compress
        $params["Body"] = [System.Text.Encoding]::UTF8.GetBytes($json)
        $params["ContentType"] = "application/json; charset=utf-8"
    }
    try {
        $resp = Invoke-WebRequest @params
    } catch {
        $detail = $_.ErrorDetails.Message
        if (-not $detail) { $detail = $_.Exception.Message }
        throw "$Method $Path that bai: $detail"
    }
    $stream = $resp.RawContentStream
    if ($null -eq $stream -or $stream.Length -eq 0) { return $null }
    $stream.Position = 0
    $text = (New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)).ReadToEnd()
    if (-not $text) { return $null }
    # ForEach-Object tach mang JSON thanh tung phan tu (PowerShell 5.1 tra ve ca mang nhu mot doi tuong)
    return ($text | ConvertFrom-Json | ForEach-Object { $_ })
}

function Get-StatusCode([string]$Url, [string]$Range = $null) {
    # curl.exe co san tu Windows 10; dung de gui header Range (PowerShell 5.1 khong cho dat Range qua -Headers)
    $curlArgs = @("-s", "-o", "NUL", "-w", "%{http_code}")
    if ($Range) { $curlArgs += @("-H", "Range: bytes=$Range") }
    $curlArgs += $Url
    return (& curl.exe @curlArgs)
}

# ---------------------------------------------------------------------------
Step "1. Kiem tra API dang chay"
try {
    $health = Invoke-Api -Path "/health"
} catch {
    Bad "Khong goi duoc $Api/health. API (uvicorn) da chay chua?"
    exit 1
}
if ($health.status -eq "ok") { Ok "API $($health.app_version), yt-dlp $($health.yt_dlp_version), DB revision $($health.database.revision)" }
else { Bad "API bao: $($health.database.error)"; exit 1 }

foreach ($tool in @("ffmpeg", "deno")) {
    if (Get-Command $tool -ErrorAction SilentlyContinue) { Ok "Tim thay $tool" }
    else { Bad "Khong tim thay $tool trong PATH. Worker can no de tai video (winget install Gyan.FFmpeg DenoLand.Deno)" }
}

# ---------------------------------------------------------------------------
Step "2. Dang nhap admin"
if (-not $Password) {
    $secure = Read-Host "Mat khau admin" -AsSecureString
    $Password = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
$admin = (Invoke-Api -Method POST -Path "/auth/admin" -Body @{ password = $Password }).access_token
Ok "Da dang nhap"

# ---------------------------------------------------------------------------
Step "3. Tao danh muc test"
$category = @(Invoke-Api -Path "/admin/categories" -Token $admin) | Where-Object { $_.slug -eq "yvm-test" } | Select-Object -First 1
if (-not $category) {
    $category = Invoke-Api -Method POST -Path "/admin/categories" -Token $admin -Body @{ name = "YVM Test"; slug = "yvm-test" }
}
Ok "Danh muc '$($category.name)' (id $($category.id))"

# ---------------------------------------------------------------------------
Step "4. Xem truoc video (chua tai)"
$preview = Invoke-Api -Method POST -Path "/admin/preview" -Token $admin -Body @{ url = $Video }
if ($preview.kind -ne "video") { Bad "Link nay la playlist. Hay dung link mot video."; exit 1 }
$item = $preview.items[0]
Ok "$($item.title) | kenh: $($item.channel_name) | $($item.duration_sec) giay | da co trong thu vien: $($item.in_library)"

# ---------------------------------------------------------------------------
Step "5. Them vao hang doi va cho worker tai"
$job = @(Invoke-Api -Method POST -Path "/admin/downloads" -Token $admin -Body @{ items = @($Video); category_ids = @($category.id) })[0]
Ok "Job $($job.id) da vao hang doi"
$deadline = (Get-Date).AddMinutes($TimeoutMinutes)
$lastShown = -1
while ($true) {
    $job = @(Invoke-Api -Path "/admin/downloads" -Token $admin) | Where-Object { $_.id -eq $job.id } | Select-Object -First 1
    if ($job.status -eq "done") { Ok "Tai xong"; break }
    if ($job.status -eq "failed") { Bad "Tai that bai: $($job.error)"; exit 1 }
    $pct = [int]($job.progress * 100)
    if ($pct -ne $lastShown) { Info "trang thai: $($job.status), $pct%"; $lastShown = $pct }
    if ((Get-Date) -gt $deadline) {
        Bad "Qua $TimeoutMinutes phut van chua xong. Worker (python -m app.worker) da chay chua?"
        exit 1
    }
    Start-Sleep -Seconds 3
}
$videoInfo = Invoke-Api -Path "/admin/videos/$($job.video_id)" -Token $admin
Ok "Video id $($videoInfo.id): $($videoInfo.width)x$($videoInfo.height), $([math]::Round($videoInfo.filesize / 1MB, 1)) MB"
if ($videoInfo.height -gt 720) { Bad "Chieu cao $($videoInfo.height)p lon hon 720p mac dinh" }

# ---------------------------------------------------------------------------
Step "6. Tao ho so con (test) va dang nhap"
$kidProfile = @(Invoke-Api -Path "/admin/profiles" -Token $admin) | Where-Object { $_.name -eq "YVM Test" } | Select-Object -First 1
if (-not $kidProfile) {
    $kidProfile = Invoke-Api -Method POST -Path "/admin/profiles" -Token $admin -Body @{ name = "YVM Test"; category_ids = @($category.id) }
} elseif ($kidProfile.category_ids -notcontains $category.id) {
    $kidProfile = Invoke-Api -Method PATCH -Path "/admin/profiles/$($kidProfile.id)" -Token $admin -Body @{ category_ids = @(@($kidProfile.category_ids) + $category.id) }
}
$kid = (Invoke-Api -Method POST -Path "/auth/profile/$($kidProfile.id)" -Body @{ pin = $null }).access_token
Ok "Ho so '$($kidProfile.name)' (id $($kidProfile.id)) da dang nhap"

# ---------------------------------------------------------------------------
Step "7. Con thay video va phat duoc"
$list = Invoke-Api -Path "/me/videos?category_id=$($category.id)" -Token $kid
if (@($list.items | Where-Object { $_.id -eq $videoInfo.id }).Count -eq 1) { Ok "Video co trong danh sach cua con ($($list.total) video trong danh muc)" }
else { Bad "Video khong hien trong danh sach cua con" }

$detail = Invoke-Api -Path "/me/videos/$($videoInfo.id)" -Token $kid
$streamUrl = "$BaseUrl$($detail.stream_url)"
$thumbUrl = "$BaseUrl$($detail.thumb_url)"

$code = Get-StatusCode $streamUrl "0-99"
if ($code -eq "206") { Ok "Tua video duoc (Range tra ve 206)" } else { Bad "Range tra ve $code, mong doi 206" }
$code = Get-StatusCode $thumbUrl
if ($code -eq "200") { Ok "Anh thumbnail tai duoc" } else { Bad "Thumbnail tra ve $code" }

# ---------------------------------------------------------------------------
Step "8. Luu tien do xem"
Invoke-Api -Method PUT -Path "/me/progress/$($videoInfo.id)" -Token $kid -Body @{ position_sec = 10 } | Out-Null
$cont = Invoke-Api -Path "/me/continue" -Token $kid
if (@($cont.items | Where-Object { $_.id -eq $videoInfo.id }).Count -eq 1) { Ok "Video nam trong muc Xem tiep" }
else { Bad "Video khong nam trong muc Xem tiep" }

# ---------------------------------------------------------------------------
Step "9. Kiem tra tren iPhone"
$ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.PrefixOrigin -ne "WellKnown" } |
    Select-Object -ExpandProperty IPAddress)
$port = ([Uri]$BaseUrl).Port
Info "Mo link duoi day bang Safari tren iPhone (cung mang Wi-Fi voi PC). Link het han sau 12 gio."
foreach ($ip in $ips) {
    Write-Host "        http://$($ip):$port$($detail.stream_url)" -ForegroundColor Yellow
}
Info "Neu iPhone khong mo duoc: cho phep Python qua Windows Firewall (mang Private) va chay uvicorn voi --host 0.0.0.0"

# ---------------------------------------------------------------------------
if ($Cleanup) {
    Step "10. Don dep"
    Invoke-Api -Method DELETE -Path "/admin/profiles/$($kidProfile.id)" -Token $admin | Out-Null
    Invoke-Api -Method DELETE -Path "/admin/categories/$($category.id)" -Token $admin | Out-Null
    Ok "Da xoa ho so va danh muc test (video van giu trong thu vien)"
}

Write-Host ""
if ($script:Failures -eq 0) { Write-Host "KET QUA: TAT CA DEU DAT" -ForegroundColor Green; exit 0 }
else { Write-Host "KET QUA: $($script:Failures) muc LOI, xem cac dong [LOI] o tren" -ForegroundColor Red; exit 1 }
