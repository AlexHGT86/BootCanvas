[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string]$Backup,[Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Destination){throw 'Use a new folder'}
$hashes=Get-Content -LiteralPath "$Backup/SHA256.json" -Raw | ConvertFrom-Json
$files='BootLauncher.exe','Frames.exe','10.gt'
foreach($file in $files){
 if((Get-FileHash -LiteralPath "$Backup/$file").Hash -ne $hashes.$file){throw "Invalid backup: $file"}
}
if(!$PSCmdlet.ShouldProcess($Destination,'Recover portable copy')){return}
$dir=(New-Item -ItemType Directory -Path $Destination).FullName
foreach($file in $files){
 [IO.File]::Copy((Get-Item -LiteralPath "$Backup/$file").FullName,"$dir/$file")
 if((Get-FileHash -LiteralPath "$dir/$file").Hash -ne $hashes.$file){throw "Restore failed: $file"}
}
$hashes | ConvertTo-Json | Set-Content -LiteralPath "$dir/SHA256.json"
