<#
.SYNOPSIS
    매일 07:05 Windows PC에서 Playwright(Chromium)로 기흥역세권 6단지 + 기흥구 확장 단지 84㎡
    네이버 매매·전세·월세 호가를 동시 수집하고
    frontend/public/data/list_41463.json · list_41463_b.json · list_41463_rent.json ·
    listings_index.json · meta.json · alerts.json 을 갱신 후 git push 한다.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\run_listings_pc.ps1
    powershell -ExecutionPolicy Bypass -File scripts\run_listings_pc.ps1 -DryRun -NoPush
#>
param(
    [switch]$DryRun,
    [switch]$NoPush,
    [switch]$Headed,
    [string]$Complex = ""
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$LogDir = Join-Path $RepoRoot "logs"
$LogFile = Join-Path $LogDir "listings_pc.log"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Write-Log {
    param([string]$Message)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] $Message"
    Write-Output $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Invoke-Native {
    <#
    Windows PowerShell 5.1에서 $ErrorActionPreference="Stop" + 2>&1 조합은
    git pull/push가 stderr에 출력하는 정상 안내("From https://...")를
    NativeCommandError로 예외 중단시킨다. Continue 범위에서 실행해 출력을 수집하고
    실제 종료 코드($LASTEXITCODE)로 성공/실패를 판정한다.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @()
    )
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $raw = & $FilePath @Arguments 2>&1
        $code = $LASTEXITCODE
        $lines = @()
        foreach ($item in $raw) {
            if ($item -is [System.Management.Automation.ErrorRecord]) {
                $lines += $item.Exception.Message
            } else {
                $lines += [string]$item
            }
        }
    } finally {
        $ErrorActionPreference = $prevPref
    }
    return [PSCustomObject]@{
        Output   = $lines
        ExitCode = $code
    }
}

Set-Location $RepoRoot
Write-Log "=== SweetHome PC Playwright 호가 수집 시작 (DryRun=$DryRun, NoPush=$NoPush) ==="

# 1. 작업 트리 오염 방지: 매물 스냅샷 파일 외 수정 사항이 있으면 pull/push 충돌을 피하기 위해 중단
$statusRes = Invoke-Native "git" @("status", "--porcelain")
$dirty = $statusRes.Output | Where-Object {
    $_ -and ($_ -notmatch 'frontend/public/data/(list_41463|list_41463_b|list_41463_rent|listings_index|listings_history|meta|alerts)\.json$')
}
if ($dirty -and -not $DryRun -and -not $NoPush) {
    Write-Log "경고: 매물 스냅샷 외 미커밋 변경 사항이 있어 자동 git pull/push를 중단합니다."
    Write-Log ($dirty -join "; ")
    exit 0
}

# 2. 최신 main 동기화 (07:00 Actions 스냅샷 반영)
if (-not $DryRun) {
    Write-Log "git pull --rebase origin main 실행"
    $pullRes = Invoke-Native "git" @("pull", "--rebase", "origin", "main")
    Write-Log ($pullRes.Output -join " | ")
    if ($pullRes.ExitCode -ne 0) {
        Write-Log "오류: git pull --rebase 실패(exit=$($pullRes.ExitCode))"
        exit $pullRes.ExitCode
    }
}

# 3. Playwright(Chromium)로 기흥역세권 6단지 + 기흥구 확장 단지 84㎡ 네이버 매매·전세·월세 호가 동시 수집
$pyArgs = @(
    "backend/scripts/collect_listings_playwright.py",
    "--out", "frontend/public/data",
    "--trade-types", "sale,jeonse,monthly",
    "--sync-meta"
)
if ($DryRun) { $pyArgs += "--dry-run" }
if ($Headed) { $pyArgs += "--headed" }
if ($Complex) { $pyArgs += @("--complex", $Complex) }

Write-Log ("수집 실행: python " + ($pyArgs -join " "))
$collectRes = Invoke-Native "python" $pyArgs
$typeSummaryLine = $null
foreach ($l in $collectRes.Output) {
    $lineStr = [string]$l
    Write-Log $lineStr
    if ($lineStr -match '유형별 수집 요약:') {
        $typeSummaryLine = $lineStr
    }
}
if ($typeSummaryLine) {
    Write-Log ("전월세 유형별 성공/실패 요약: " + $typeSummaryLine)
} else {
    Write-Log ("전월세 유형별 성공/실패 요약: 요약 미출력 (exit=$($collectRes.ExitCode))")
}
if ($collectRes.ExitCode -ne 0) {
    Write-Log "오류: Playwright 수집 스크립트 실패(exit=$($collectRes.ExitCode))"
    exit $collectRes.ExitCode
}

if ($DryRun -or $NoPush) {
    Write-Log "DryRun/NoPush 모드 — git commit/push 생략 후 종료"
    exit 0
}

# 4. 매물 스냅샷 파일만 선택 스테이징 (민감정보·로컬 파일 커밋 원천 차단)
$candidateFiles = @(
    "frontend/public/data/list_41463.json",
    "frontend/public/data/list_41463_b.json",
    "frontend/public/data/list_41463_rent.json",
    "frontend/public/data/listings_index.json",
    "frontend/public/data/listings_history.json",
    "frontend/public/data/meta.json",
    "frontend/public/data/alerts.json"
)
$targetFiles = @($candidateFiles | Where-Object { Test-Path (Join-Path $RepoRoot $_) })
$addRes = Invoke-Native "git" (@("add", "--") + $targetFiles)
if ($addRes.ExitCode -ne 0) {
    Write-Log "오류: git add 실패(exit=$($addRes.ExitCode)): $($addRes.Output -join ' | ')"
    exit $addRes.ExitCode
}
$diffRes = Invoke-Native "git" @("diff", "--cached", "--quiet")
if ($diffRes.ExitCode -eq 0) {
    Write-Log "변경된 호가 스냅샷 없음 — 커밋·푸시 생략"
} else {
    $nowKst = Get-Date -Format "yyyy-MM-dd HH:mm"
    $commitMsg = "chore(data): PC Playwright 네이버 호가 갱신 ($nowKst KST)"
    Write-Log "git commit: $commitMsg"
    $commitRes = Invoke-Native "git" @("commit", "-m", $commitMsg)
    Write-Log ($commitRes.Output -join " | ")
    if ($commitRes.ExitCode -ne 0) {
        Write-Log "오류: git commit 실패(exit=$($commitRes.ExitCode))"
        exit $commitRes.ExitCode
    }

    # 푸시 직전 원격 변경 재확인 (Actions와 경합 시 충돌 방지)
    $pull2Res = Invoke-Native "git" @("pull", "--rebase", "origin", "main")
    Write-Log ($pull2Res.Output -join " | ")
    if ($pull2Res.ExitCode -ne 0) {
        Write-Log "오류: 푸시 전 git pull --rebase 실패(exit=$($pull2Res.ExitCode))"
        exit $pull2Res.ExitCode
    }

    $pushRes = Invoke-Native "git" @("push", "origin", "main")
    Write-Log ($pushRes.Output -join " | ")
    if ($pushRes.ExitCode -ne 0) {
        Write-Log "오류: git push 실패(exit=$($pushRes.ExitCode))"
        exit $pushRes.ExitCode
    }
    Write-Log "=== 완료: origin/main 푸시 성공 ==="
}

# 5. 작업 6-3 선택지 ①(지연 0분): push 직후 PC에서 매물 급매·호가인하 텔레그램 알림 발송
#    TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 미설정 시 안전 생략(exit 0), 토큰 값은 로그에 남기지 않는다.
Write-Log "텔레그램 알림 발송 체크(notify_alerts.py) 실행"
$notifyRes = Invoke-Native "python" @("backend/scripts/notify_alerts.py", "--alerts", "frontend/public/data/alerts.json", "--state", "state/alert_sent.json")
foreach ($nl in $notifyRes.Output) {
    Write-Log ([string]$nl)
}
exit 0
