# 安装 devpipeline-skills（Windows / PowerShell）
# 用法：
#   pwsh scripts/install.ps1                      # 装全部到 $HOME\.claude\skills
#   pwsh scripts/install.ps1 -Target D:\my-skills  # 装到自定义目录
#   pwsh scripts/install.ps1 -Stage testing        # 只装某个阶段
param(
    [string]$Target = (Join-Path $HOME ".claude\skills"),
    [ValidateSet("", "requirement", "coding", "testing", "deploy", "troubleshooting")]
    [string]$Stage = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$SkillsDir = Join-Path $Root ".agents\skills"

if (-not (Test-Path $SkillsDir)) { throw "找不到 .agents\skills 目录：$SkillsDir" }
New-Item -ItemType Directory -Force -Path $Target | Out-Null

$count = 0
Get-ChildItem -Path $SkillsDir -Directory | ForEach-Object {
    $skillFile = Join-Path $_.FullName "SKILL.md"
    if (-not (Test-Path $skillFile)) { return }
    if ($Stage -and -not (Select-String -Path $skillFile -Pattern "stage: $Stage$" -Quiet)) { return }

    $dest = Join-Path $Target $_.Name
    if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
    Copy-Item -Recurse -Path $_.FullName -Destination $dest
    Write-Output "installed: $($_.Name) -> $dest"
    $script:count++
}

Write-Output "完成：$count 个 Skill 已安装到 $Target"
Write-Output "重启 Agent 会话后生效。"
