# AD Cyber Range, plan day 14: install cloudbase-init in the release build. The installer must match
# the pinned SHA-256 (CLOUDBASE_INIT_SHA256) and carry a valid signature from Cloudbase Solutions.
# The service runs as LocalSystem, so no extra local account is created.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$installer = Join-Path -Path $env:TEMP -ChildPath 'CloudbaseInitSetup_x64.msi'
Invoke-WebRequest -Uri $env:CLOUDBASE_INIT_URL -OutFile $installer -UseBasicParsing

$hash = (Get-FileHash -Path $installer -Algorithm SHA256).Hash
if ($hash -ne $env:CLOUDBASE_INIT_SHA256) {
    throw "cloudbase-init installer hash $hash does not match the pinned one."
}
$signature = Get-AuthenticodeSignature -FilePath $installer
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notlike '*Cloudbase Solutions*') {
    throw "cloudbase-init installer signature: $($signature.Status), $($signature.SignerCertificate.Subject)"
}
Write-Output "Verified: SHA-256 $hash, signed by $($signature.SignerCertificate.Subject)"

$msiexec = @{
    FilePath     = 'msiexec.exe'
    ArgumentList = '/i', "`"$installer`"", '/qn', '/norestart', '/l*v', 'C:\Windows\Temp\cloudbase-init-install.log', 'RUN_SERVICE_AS_LOCAL_SYSTEM=1'
    Wait         = $true
    PassThru     = $true
}
$run = Start-Process @msiexec
if ($run.ExitCode -notin 0, 3010) {
    throw "cloudbase-init installer failed with exit code $($run.ExitCode)."
}
Remove-Item -Path $installer

# It must first run on a clone, with the clone's configuration drive: never here.
Stop-Service -Name cloudbase-init -ErrorAction SilentlyContinue
Get-Service -Name cloudbase-init | Format-Table -AutoSize Name, Status, StartType
