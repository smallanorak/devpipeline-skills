# 把 D:\workspaces 下各项目的技能同步到当前登录的豆包账号
# 用法: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\deploy-doubao.ps1 [-DryRun]
param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$workspaces = Split-Path -Parent $repo
$sync = Join-Path $workspaces "skills-sync\sync-doubao-skills.ps1"

if (-not (Test-Path -LiteralPath $sync)) {
    throw "找不到统一同步脚本: $sync"
}

if ($DryRun) {
    & $sync -DryRun
} else {
    & $sync
}
if ($LASTEXITCODE -ne 0) { throw "技能同步失败，退出码 $LASTEXITCODE" }