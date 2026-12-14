#!/usr/bin/env pwsh
#Requires -Version 5.1
<#
  在 GitHub Runner（无交互桌面）上启动 exe，确认它不会立刻退出。
  用法: pwsh ./scripts/smoke_test.ps1 -Path dist/bburmazhy.exe -Seconds 8
#>
param(
    [Parameter(Mandatory = $true)][string]$Path,
    [int]$Seconds = 8
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $Path)) {
    Write-Host "::error::找不到文件: $Path"
    exit 1
}

$full = (Resolve-Path -LiteralPath $Path).Path
Write-Host "启动 $full ，观察 ${Seconds} 秒..."

$proc = Start-Process -FilePath $full -PassThru -WorkingDirectory (Split-Path -Parent $full)

Start-Sleep -Seconds $Seconds

if ($proc.HasExited) {
    Write-Host "::error::exe 在 ${Seconds} 秒内退出，退出码 $($proc.ExitCode)"
    exit 1
}

Write-Host "exe 已运行 ${Seconds} 秒未退出，正常"
Stop-Process -Id $proc.Id -Force
Start-Sleep -Seconds 1
exit 0
