# 一键测试 + 打包 + 自检。
#
# 用法（在项目根目录）：
#   .\build.ps1
#   .\build.ps1 -NoInstall          # 已装好依赖时
#   .\build.ps1 -SkipSmokeTest      # 跳过 exe 启动自检
#
# 产物：dist\德州练习.exe
[CmdletBinding()]
param(
    [switch]$NoInstall,
    [switch]$SkipSmokeTest
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$SpecFile = Join-Path $ProjectRoot "packaging\texas_practice.spec"
$ExeFile = Join-Path $ProjectRoot "dist\德州练习.exe"

function Invoke-Python {
    param([string[]]$PythonArgs)
    & python @PythonArgs
    if ($LASTEXITCODE -ne 0) {
        throw "python $($PythonArgs -join ' ') 失败，退出码 $LASTEXITCODE"
    }
}

Push-Location $ProjectRoot
try {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw "找不到 python。请安装 Python 3.8+ 并加入 PATH。"
    }

    if (-not $NoInstall) {
        Write-Host "==> 安装依赖" -ForegroundColor Cyan
        Invoke-Python -PythonArgs @("-m", "pip", "install", "-r", "requirements-dev.txt")
    }

    Write-Host "==> 运行测试" -ForegroundColor Cyan
    Invoke-Python -PythonArgs @("-m", "pytest", "-q")

    Write-Host "==> PyInstaller 打包" -ForegroundColor Cyan
    Invoke-Python -PythonArgs @("-m", "PyInstaller", $SpecFile, "--noconfirm", "--clean")

    if (-not (Test-Path $ExeFile)) {
        throw "打包结束但找不到产物：$ExeFile"
    }

    if (-not $SkipSmokeTest) {
        Write-Host "==> exe 无窗口自检" -ForegroundColor Cyan
        $process = Start-Process -FilePath $ExeFile -ArgumentList "--smoke-test" -PassThru
        if (-not $process.WaitForExit(60000)) {
            try { $process.Kill() } catch { }
            throw "exe 自检超时（60 秒）"
        }
        if ($process.ExitCode -ne 0) {
            throw "exe 自检失败，退出码 $($process.ExitCode)。如生成 error.log，请查看。"
        }
    }

    $sizeMb = [math]::Round((Get-Item $ExeFile).Length / 1MB, 1)
    $hash = (Get-FileHash $ExeFile -Algorithm SHA256).Hash
    Write-Host ""
    Write-Host "打包完成：$ExeFile" -ForegroundColor Green
    Write-Host "大小：$sizeMb MB"
    Write-Host "SHA256：$hash"
    Write-Host "运行：$ExeFile"
}
finally {
    Pop-Location
}
