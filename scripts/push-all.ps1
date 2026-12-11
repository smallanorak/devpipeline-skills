# 一条命令把改动同时推到 GitHub 与 Gitee
# 用法：pwsh scripts/push-all.ps1 "feat: 提交说明"
param(
    [string]$Message = 'chore: 同步提交'
)

$ErrorActionPreference = 'Stop'

git rev-parse --show-toplevel | Out-Null
$status = git status --porcelain

if ($status) {
    git add -A
    git commit -m $Message | Out-Null
    Write-Output "已提交：$Message"
}
else {
    Write-Output '工作区干净，直接推送已有提交'
}

$branch = git rev-parse --abbrev-ref HEAD
$remotes = @('origin', 'gitee')

foreach ($remote in $remotes) {
    $url = git remote get-url $remote 2>$null
    if ($LASTEXITCODE -eq 0 -and $url) {
        Write-Output "-> push $remote ($url)"
        git push $remote "$branch"
        if ($LASTEXITCODE -ne 0) { throw "推送 $remote 失败" }
    }
    else {
        Write-Output "跳过：未配置 remote $remote"
    }
}

Write-Output "完成。当前 HEAD：$((git rev-parse --short HEAD))"