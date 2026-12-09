<#
.SYNOPSIS
    매일 아침 07:05 Windows 작업 스케줄러에 SweetHome Playwright 네이버 호가 수집 작업을 등록한다.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\register_listings_task.ps1
#>
param(
    [string]$TaskName = "SweetHome_Daily_Listings_0705",
    [string]$Time = "07:05",
    [ValidateSet("Interactive", "S4U")]
    [string]$LogonType = "Interactive"
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RunnerScript = Join-Path $RepoRoot "scripts\run_listings_pc.ps1"
if (-not (Test-Path $RunnerScript)) {
    throw "실행 스크립트를 찾을 수 없습니다: $RunnerScript"
}

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$RunnerScript`"" `
    -WorkingDirectory $RepoRoot

$trigger = New-ScheduledTaskTrigger -Daily -At $Time

# 작업 6-1 · 7-1: 절전 모드 해제하여 실행(-WakeToRun) · 네트워크 사용 가능 시 실행 · 지연 시 즉시 보정 실행(-StartWhenAvailable)
# 네트워크가 순간 불안정해 실패하면 15분 뒤 1회 자동 재시도(-RestartCount 1 -RestartInterval 15m).
# 참고: Git Credential Manager(manager)는 Interactive 세션(화면 잠금 상태 포함)의 DPAPI 자격증명을 사용하므로
# 24시간 상시 로그인 PC에서는 기본값 Interactive를 권장한다(로그오프 실행이 필요하면 SSH 키 구성 후 -LogonType S4U 사용).
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -WakeToRun `
    -RunOnlyIfNetworkAvailable `
    -RestartCount 1 `
    -RestartInterval (New-TimeSpan -Minutes 15) `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 20)

$principal = New-ScheduledTaskPrincipal `
    -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
    -LogonType $LogonType `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description "SweetHome: 매일 07:05 Playwright(Chromium)로 기흥역세권 6단지 + 기흥구 확장 단지 84㎡ 네이버 매매·전세·월세 호가를 수집해 list_41463(_b/_rent).json·listings_index.json 갱신 후 git push" `
    -Force | Out-Null

Write-Output "작업 스케줄러 등록 완료: $TaskName (매일 $Time)"
Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State, @{N="NextRunTime";E={(Get-ScheduledTaskInfo -TaskName $_.TaskName).NextRunTime}}
