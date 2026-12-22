#requires -Version 5.1
<#
.SYNOPSIS
    把仓库内的 Skill 主源 .agents/skills 同步给各 Agent 客户端的 skills 目录。

.DESCRIPTION
    本仓库只有一份 Skill 源：.agents/skills。
    Claude Code、Cursor 等客户端各自约定从 .claude/skills、.cursor/skills 读取，
    这里用链接（Windows 上是目录联接 junction，无需管理员）指过去，避免多份拷贝互相漂移。

    这些链接目录已在 .gitignore 中排除，不会进提交；换机器后重新执行本脚本即可。

.PARAMETER Agents
    要同步的客户端目录，默认 .claude 和 .cursor。传 "*" 表示全部支持的客户端。

.PARAMETER Remove
    删除本脚本创建的链接目录。

.PARAMETER Status
    只查看各客户端链接现状，不做修改。

.EXAMPLE
    pwsh tools/sync-skills.ps1

.EXAMPLE
    pwsh tools/sync-skills.ps1 -Status

.EXAMPLE
    pwsh tools/sync-skills.ps1 -Remove
#>
[CmdletBinding()]
param(
    [string[]]$Agents = @('.claude', '.cursor'),
    [switch]$Remove,
    [switch]$Status
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Source = Join-Path $Root '.agents\skills'

if (-not (Test-Path -LiteralPath $Source -PathType Container)) {
    throw "找不到 Skill 主源：$Source"
}

$Supported = @('.claude', '.cursor')
if ($Agents -contains '*') { $Agents = $Supported }

$unknown = $Agents | Where-Object { $Supported -notcontains $_ }
if ($unknown) { throw "不支持的客户端：$($unknown -join ', ')；可选 $($Supported -join ', ')" }

$isWindowsHost = ($env:OS -eq 'Windows_NT')

function Get-LinkTarget {
    param([string]$Path)
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.LinkType) { return $null }
    # pwsh 7 返回数组，Windows PowerShell 5.1 返回字符串
    $target = @($item.Target)[0]
    if (-not $target) { return '' }
    return [System.IO.Path]::GetFullPath($target)
}

function New-Link {
    param([string]$Path, [string]$Value)
    if ($isWindowsHost) {
        New-Item -ItemType Junction -Path $Path -Value $Value | Out-Null
    }
    else {
        New-Item -ItemType SymbolicLink -Path $Path -Value $Value | Out-Null
    }
}

foreach ($agent in $Agents) {
    $linkPath = Join-Path (Join-Path $Root $agent) 'skills'
    $rel = "$agent/skills"

    $exists = Test-Path -LiteralPath $linkPath
    $target = if ($exists) { Get-LinkTarget -Path $linkPath } else { $null }

    if ($Status) {
        if (-not $exists) {
            Write-Output "[缺失] $rel"
        }
        elseif ($null -eq $target) {
            Write-Output "[真实目录] $rel（不是链接，请自行确认内容后清理）"
        }
        elseif ($target -eq $Source) {
            Write-Output "[正常] $rel -> .agents/skills"
        }
        else {
            Write-Output "[指向错误] $rel -> $target"
        }
        continue
    }

    if ($Remove) {
        if ($exists -and $null -ne $target) {
            # 只删链接本身，不递归，避免误删真实目录里的文件
            (Get-Item -LiteralPath $linkPath -Force).Delete()
            Write-Output "已移除 $rel"
        }
        elseif ($exists) {
            Write-Output "[跳过] $rel 是真实目录，不是本脚本创建的链接"
        }
        else {
            Write-Output "[跳过] $rel 不存在"
        }
        continue
    }

    if ($exists -and $null -eq $target) {
        Write-Output "[跳过] $rel 已存在且是真实目录，未覆盖；请先移走其中的内容"
        continue
    }

    if ($exists -and $target -eq $Source) {
        Write-Output "[已就绪] $rel -> .agents/skills"
        continue
    }

    if ($exists) {
        (Get-Item -LiteralPath $linkPath -Force).Delete()
        Write-Output "移除失效链接 $rel"
    }

    New-Link -Path $linkPath -Value $Source
    Write-Output "[创建] $rel -> .agents/skills"
}

if (-not $Status -and -not $Remove) {
    $count = (Get-ChildItem -LiteralPath $Source -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'SKILL.md') }).Count
    Write-Output "完成：$count 个 Skill 已同步到 $($Agents -join ', ')"
}
