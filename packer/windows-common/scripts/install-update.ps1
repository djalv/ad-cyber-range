# AD Cyber Range, plan day 14: install a cumulative update from Microsoft's catalog, for an image
# Windows Update does not keep current (the WS2022 evaluation stopped at 2023-11, KB5032198). Does
# nothing when WINDOWS_CU_URL is empty. The package must match the
# pinned SHA-256 (WINDOWS_CU_SHA256) and carry Microsoft's signature. The .msu is expanded and its
# cabinets added with DISM, the servicing stack (SSU-*.cab) first: wusa.exe refuses to run in a
# WinRM session, and this DISM does not take an .msu ("The request is not supported"). A restart
# must follow.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

if (-not $env:WINDOWS_CU_URL) {
    Write-Output 'No cumulative update from the catalog for this image.'
    exit 0
}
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

$extracted = Join-Path -Path $env:TEMP -ChildPath $env:WINDOWS_CU_KB
New-Item -ItemType Directory -Path $extracted -Force | Out-Null
& expand.exe '-f:*' $package $extracted | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "expand.exe failed on $env:WINDOWS_CU_KB with exit code $LASTEXITCODE."
}
$cabinets = Get-ChildItem -Path $extracted -Filter '*.cab' |
    Where-Object { $_.Name -ne 'WSUSSCAN.cab' } |
    Sort-Object -Property @{ Expression = { $_.Name -notlike 'SSU-*' } }, Name
foreach ($cabinet in $cabinets) {
    & dism.exe /Online /Add-Package "/PackagePath:$($cabinet.FullName)" /NoRestart /Quiet
    if ($LASTEXITCODE -notin 0, 3010) {
        throw "DISM failed to add $($cabinet.Name) with exit code $LASTEXITCODE."
    }
    Write-Output "Added $($cabinet.Name) (DISM exit code $LASTEXITCODE)"
}
Remove-Item -Path $package, $extracted -Recurse
Write-Output "$env:WINDOWS_CU_KB installed; restarting next."
