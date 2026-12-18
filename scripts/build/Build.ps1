param([switch]$Tests,[string]$Zig='zig.exe')
$ErrorActionPreference='Stop'
$zig=(Get-Command $Zig -CommandType Application | Select-Object -First 1).Source
$tools=Split-Path $zig
$root=[IO.Directory]::CreateDirectory("$PSScriptRoot/../../out").FullName
Copy-Item "$PSScriptRoot/*.def" $root
$cache=Join-Path $root '.cache'
[void][IO.Directory]::CreateDirectory($cache)
$old=@($env:ZIG_GLOBAL_CACHE_DIR,$env:ZIG_LOCAL_CACHE_DIR,$env:TEMP,$env:TMP)
Push-Location $root
try {
 $env:ZIG_GLOBAL_CACHE_DIR=$cache
 $env:ZIG_LOCAL_CACHE_DIR=$cache
 $env:TEMP=$cache
 $env:TMP=$cache
 & $zig dlltool -m i386:x86-64 -d Kernel.def -l Kernel.lib
 if($LASTEXITCODE){throw 'Import library failed'}
 foreach($d in 'User32','Gdi32','Ntdll','Shell','Cabinet'){
  & $zig dlltool -m i386:x86-64 -d "$d.def" -l "$d.lib"
  if($LASTEXITCODE){throw $d}
 }
 function Build-LauncherBinary([string]$Source,[string]$Target){
  $obj=[IO.Path]::ChangeExtension($Target,'.obj')
  & $zig clang -cc1 -triple x86_64-w64-windows-gnu -emit-obj -Os -ferror-limit 3 -fms-extensions -fdeclspec -D_WIN32=1 -D_WIN64=1 -D__MINGW32__=1 -D__MINGW64__=1 '-fgnuc-version=4.2.1' -x c++ -std=c++17 -isystem "$tools/lib/include" -isystem "$tools/lib/libc/include/any-windows-any" -o $obj $Source
  if($LASTEXITCODE){throw "Compile failed: $Source"}
  & $zig lld-link /entry:BootMain /subsystem:windows /nodefaultlib /timestamp:0 "/out:$Target" $obj Kernel.lib User32.lib Gdi32.lib Ntdll.lib Shell.lib Cabinet.lib
  if($LASTEXITCODE){throw "Link failed: $Source"}
 }
 Build-LauncherBinary ../src/launcher/BootLauncher.cpp BootLauncher.exe
 Build-LauncherBinary ../src/player/Frames.cpp Frames.exe
 if($Tests){
  Build-LauncherBinary ../tests/Stall.cpp Stall.exe
  Build-LauncherBinary ../tests/Sim.cpp Sim.exe
 }
}finally{
 Pop-Location
 $env:ZIG_GLOBAL_CACHE_DIR,$env:ZIG_LOCAL_CACHE_DIR,$env:TEMP,$env:TMP=$old
}
