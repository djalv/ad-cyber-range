# AD Cyber Range, plan day 14: install a cumulative update from Microsoft's catalog. Windows Update
# offered this image nothing newer than the 2023-11 update (KB5032198). The package must match the
# pinned SHA-256 (WINDOWS_CU_SHA256) and carry Microsoft's signature. DISM, not wusa.exe: wusa
# refuses to run in a WinRM session. A restart must follow.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$package = Join-Path -Path $env:TEMP -ChildPath "$env:WINDOWS_CU_KB.msu"
Invoke-WebRequest -Uri $env:WINDOWS_CU_URL -OutFile $package -UseBasicParsing

$hash = (Get-FileHash -Path $package -Algorithm SHA256).Hash
if ($hash -ne $env:WINDOWS_CU_SHA256) {
    throw "$env:WINDOWS_CU_KB hash $hash does not match the pinned one."
}
$signature = Get-AuthenticodeSignature -FilePath $package
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notlike '*O=Microsoft Corporation*') {
    throw "$env:WINDOWS_CU_KB signature: $($signature.Status), $($signature.SignerCertificate.Subject)"
}
Write-Output "Verified $env:WINDOWS_CU_KB`: SHA-256 $hash, signed by $($signature.SignerCertificate.Subject)"

$dism = @{
    FilePath     = 'dism.exe'
    ArgumentList = '/Online', '/Add-Package', "/PackagePath:`"$package`"", '/NoRestart', '/Quiet'
    Wait         = $true
    PassThru     = $true
    NoNewWindow  = $true
}
$run = Start-Process @dism
if ($run.ExitCode -notin 0, 3010) {
    throw "DISM failed to add $env:WINDOWS_CU_KB with exit code $($run.ExitCode)."
}
Remove-Item -Path $package
Write-Output "$env:WINDOWS_CU_KB added (DISM exit code $($run.ExitCode)); restarting next."
