# CDP 逐帧录屏模板：按需改 URL / OUT / DURATION / 动作时间点与按钮 \u 转义
$ErrorActionPreference = 'Stop'
. 'C:\Users\HUAWEI\.jiuwenswarm\agent\workspace\skills\cdp-web-automation\scripts\cdp_lib.ps1'
$URL = 'http://127.0.0.1:8000/'
$BASE = 'D:\tmp_record'
$FR = Join-Path $BASE 'frames'
New-Item -ItemType Directory -Force -Path $FR | Out-Null
Get-ChildItem $FR -Filter *.jpg -ErrorAction SilentlyContinue | Remove-Item -Force
$tabs = Get-Tabs
$tab = $tabs | Where-Object { $_.url -like '*127.0.0.1*' } | Select-Object -First 1
if (-not $tab) { Write-Output 'FATAL no-tab'; exit 1 }
$ws = New-Ws $tab.webSocketDebuggerUrl
$null = Invoke-BringToFront $ws
function Eval([string]$js, [int]$sec = 20) { $r = Invoke-Eval $ws $js $sec $false; if ($null -eq $r) { return 'NO' }; if ($r.result -and $r.result.result) { return $r.result.result.value }; return 'X' }
$script:cdpId = 1000
function ShotJpg([string]$name) {
  $script:cdpId++; $id = $script:cdpId
  Send-Json $ws @{ id = $id; method = 'Page.captureScreenshot'; params = @{ format = 'jpeg'; quality = 82 } }
  $dl = [DateTime]::UtcNow.AddSeconds(15)
  while ([DateTime]::UtcNow -lt $dl) { $m = Recv-Json $ws 2; if ($null -eq $m) { continue }; if ($m.id -eq $id) { if ($m.result -and $m.result.data) { [IO.File]::WriteAllBytes((Join-Path $FR $name), [Convert]::FromBase64String($m.result.data)); return $true }; return $false } }
  return $false
}
$script:cdpId++; Send-Json $ws @{ id = $script:cdpId; method = 'Page.enable' }
$null = Invoke-Navigate $ws ($URL + '?v=' + (Get-Date -Format 'HHmmssfff')) 25
Start-Sleep -Seconds 9
$frames = New-Object System.Collections.ArrayList
$done = @{}; $sw = [Diagnostics.Stopwatch]::StartNew(); $n = 0; $DURATION = 90
while ($sw.Elapsed.TotalSeconds -lt $DURATION) {
  $e = [math]::Round($sw.Elapsed.TotalSeconds, 3)
  # 例：if ($e -ge 7 -and -not $done.a) { Eval "(()=>{...click...})()" | Out-Null; $done.a=$true }
  $n++; $name = ('frame_{0:d5}.jpg' -f $n); $null = ShotJpg $name
  $null = $frames.Add([pscustomobject]@{ f = $name; t = $e }); Start-Sleep -Milliseconds 300
}
[IO.File]::WriteAllText((Join-Path $BASE 'frames.json'), ($frames | ConvertTo-Json -Depth 3), (New-Object System.Text.UTF8Encoding($false)))
Write-Output ('RECORD_DONE frames=' + $n)
