[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference='Stop'
$root="$PSScriptRoot/../../out"
if(Test-Path -LiteralPath $Destination){throw 'Use a new folder'}
$files='BootLauncher.exe','Frames.exe','10.gt'
$hashes=@{}
foreach($file in $files){$hashes[$file]=(Get-FileHash -LiteralPath "$root/$file").Hash}
if(!$PSCmdlet.ShouldProcess($Destination,'Create portable copy')){return}
$dir=(New-Item -ItemType Directory -Path $Destination -ErrorAction Stop).FullName
foreach($file in $files){
 [IO.File]::Copy((Get-Item -LiteralPath "$root/$file").FullName,"$dir/$file")
 if((Get-FileHash -LiteralPath "$dir/$file").Hash -ne $hashes[$file]){throw "Copy failed: $file"}
}
$hashes | ConvertTo-Json | Set-Content -LiteralPath "$dir/SHA256.json"
