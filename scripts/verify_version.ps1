#!/usr/bin/env pwsh
#Requires -Version 5.1
<#
  检查 exe 的 Windows「详细信息」是否齐全。
  用法: pwsh ./scripts/verify_version.ps1 -Path dist/bburmazhy.exe

  注意：这段逻辑必须放在 .ps1 文件里。如果直接写在 GitHub Actions 的
  run: 中，$v / $c 会被替换成空值，导致 "An empty pipe element is not allowed"。
#>
param(
    [Parameter(Mandatory = $true)][string]$Path
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $Path)) {
    Write-Host "::error::找不到文件: $Path"
    exit 1
}

$item = Get-Item -LiteralPath $Path
$vi = $item.VersionInfo

Write-Host '----- exe 详细信息 -----'
Write-Host ("FileDescription : {0}" -f $vi.FileDescription)
Write-Host ("ProductName     : {0}" -f $vi.ProductName)
Write-Host ("FileVersion     : {0}" -f $vi.FileVersion)
Write-Host ("ProductVersion  : {0}" -f $vi.ProductVersion)
Write-Host ("LegalCopyright  : {0}" -f $vi.LegalCopyright)
Write-Host ("CompanyName     : {0}" -f $vi.CompanyName)
Write-Host ("Language        : {0} (LocaleCode {1})" -f $vi.Language, $vi.LocaleCode)
Write-Host '-------------------------'

# 需要逐项精确匹配的字段
$expected = [ordered]@{
    'FileDescription' = '《彝汉大词典》彝文识别软件'
    'ProductName'     = 'bburmazhy'
    'FileVersion'     = '1.0.0'
    'ProductVersion'  = '1.0.0'
    'LegalCopyright'  = '泸沽实验三班'
}

$ok = $true
foreach ($key in $expected.Keys) {
    $actual = [string]$vi.$key
    if ($actual -eq $expected[$key]) {
        Write-Host "OK: $key = $actual"
    }
    else {
        Write-Host "::error::$key 不匹配 -> 期望 '$($expected[$key])'，实际 '$actual'"
        $ok = $false
    }
}

# Language 要显示为「简体中文」，需要 Translation 为 2052(0x0804) + 1200(UTF-16)
if ($vi.Language -eq '简体中文') {
    Write-Host 'OK: Language = 简体中文'
}
else {
    Write-Host "::warning::Language 显示为 '$($vi.Language)'，请检查 version_info.rc 里的 Translation 是否为 [2052, 1200]"
    $ok = $false
}

# 图标：exe 的资源里应包含 RT_GROUP_ICON(14)
$br = New-Object System.IO.BinaryReader([System.IO.File]::OpenRead($item.FullName))
$hasIcon = $false
try {
    # 在 PE 资源段里查找 "ICO" 字样（PyInstaller 写入图标后会留下该特征）
    $bytes = [System.IO.File]::ReadAllBytes($item.FullName)
    $sig = [byte[]](0x49, 0x43, 0x4F)  # 'ICO'
    for ($i = 0; $i -lt $bytes.Length - 3; $i++) {
        if ($bytes[$i] -eq $sig[0] -and $bytes[$i + 1] -eq $sig[1] -and $bytes[$i + 2] -eq $sig[2]) {
            $hasIcon = $true; break
        }
    }
}
finally {
    $br.Close()
}
if ($hasIcon) {
    Write-Host 'OK: exe 内检测到图标资源'
}
else {
    Write-Host '::warning::未在 exe 中检测到图标特征，请确认 assets/app.ico 存在'
}

if ($ok) {
    Write-Host '版本信息检查通过'
    exit 0
}
Write-Host '版本信息检查未通过'
exit 1
