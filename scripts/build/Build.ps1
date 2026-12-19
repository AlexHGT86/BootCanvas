param(
    [switch]$Tests,
    [string]$Zig = 'zig.exe'
)

$ErrorActionPreference = 'Stop'
$requiredVersion = '0.15.2'

Write-Host "[BootCanvas] Build started" -ForegroundColor Cyan

# Resolve Zig compiler
$zigCommand = Get-Command $Zig -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1

if (-not $zigCommand) {
    Write-Host "[ERROR] Zig compiler not found." -ForegroundColor Red
    Write-Host ""
    Write-Host "Tested version: Zig $requiredVersion"
    Write-Host "Download: https://ziglang.org/download/"
    Write-Host ""
    Write-Host "Add Zig to your PATH or specify its location:"Write-Host 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\build\Build.ps1" -Zig "C:\path\to\zig.exe" -Tests'
    exit 1
}

$zig = $zigCommand.Source

# Check compiler version
$zigVersion = & $zig version

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Unable to determine Zig version." -ForegroundColor Red
    exit 1
}

if ($zigVersion -ne $requiredVersion) {
    Write-Warning "Zig $zigVersion detected. Tested version: $requiredVersion."
    Write-Warning "Compatibility with other versions is not guaranteed."
} else {
    Write-Host "[OK] Zig $zigVersion detected" -ForegroundColor Green
}

# Prepare build environment
$tools = Split-Path $zig
$root = [IO.Directory]::CreateDirectory("$PSScriptRoot/../../out").FullName

Copy-Item "$PSScriptRoot/*.def" $root

$cache = Join-Path $root '.cache'
[void][IO.Directory]::CreateDirectory($cache)

$old = @(
    $env:ZIG_GLOBAL_CACHE_DIR,
    $env:ZIG_LOCAL_CACHE_DIR,
    $env:TEMP,
    $env:TMP
)

Push-Location $root

try {
    $env:ZIG_GLOBAL_CACHE_DIR = $cache
    $env:ZIG_LOCAL_CACHE_DIR = $cache
    $env:TEMP = $cache
    $env:TMP = $cache

    Write-Host "[BUILD] Windows import libraries"

    & $zig dlltool -m i386:x86-64 -d Kernel.def -l Kernel.lib
    if ($LASTEXITCODE) {
        throw 'Import library failed: Kernel'
    }

    foreach ($d in 'User32','Gdi32','Ntdll','Shell','Cabinet') {
        & $zig dlltool -m i386:x86-64 -d "$d.def" -l "$d.lib"
        if ($LASTEXITCODE) {
            throw "Import library failed: $d"
        }
    }

    function Build-LauncherBinary([string]$Source,[string]$Target) {
        Write-Host "[BUILD] $Target"

        $obj = [IO.Path]::ChangeExtension($Target,'.obj')

        & $zig clang -cc1 -triple x86_64-w64-windows-gnu -emit-obj -Os -ferror-limit 3 -fms-extensions -fdeclspec -D_WIN32=1 -D_WIN64=1 -D__MINGW32__=1 -D__MINGW64__=1 '-fgnuc-version=4.2.1' -x c++ -std=c++17 -isystem "$tools/lib/include" -isystem "$tools/lib/libc/include/any-windows-any" -o $obj $Source

        if ($LASTEXITCODE) {
            throw "Compile failed: $Source"
        }

        & $zig lld-link /entry:BootMain /subsystem:windows /nodefaultlib /timestamp:0 "/out:$Target" $obj Kernel.lib User32.lib Gdi32.lib Ntdll.lib Shell.lib Cabinet.lib

        if ($LASTEXITCODE) {
            throw "Link failed: $Source"
        }
    }

    Build-LauncherBinary ../src/launcher/BootLauncher.cpp BootLauncher.exe
    Build-LauncherBinary ../src/player/Frames.cpp Frames.exe

    $targets = @('BootLauncher.exe', 'Frames.exe')

    if ($Tests) {
        Build-LauncherBinary ../tests/Stall.cpp Stall.exe
        Build-LauncherBinary ../tests/Sim.cpp Sim.exe

        $targets += @('Stall.exe', 'Sim.exe')
    }

    Write-Host ""
    Write-Host "[OK] Build completed successfully." -ForegroundColor Green
    Write-Host ""

    foreach ($target in $targets) {
        $file = Get-Item -LiteralPath $target
        Write-Host ("{0,-20} {1,8:F1} KiB" -f $file.Name, ($file.Length / 1KB))
    }

    Write-Host ""
    Write-Host "Output directory: $root"

    if ($Tests) {
        Write-Host "Test binaries compiled but not executed."
    }

} catch {
    Write-Host ""
    Write-Host "[ERROR] Build failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1

} finally {
    Pop-Location
    $env:ZIG_GLOBAL_CACHE_DIR,$env:ZIG_LOCAL_CACHE_DIR,$env:TEMP,$env:TMP = $old
}

exit 0