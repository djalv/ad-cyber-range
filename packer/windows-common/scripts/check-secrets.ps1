# AD Cyber Range, plan day 54: nothing of the build may stay in a released image. Runs right before
# sysprep: removes the files that only the build needed, then fails if an answer file with a
# password, a private key or a saved credential is still there. It never receives the build
# password, and it names what it finds without showing it. -Root is another directory in the tests.
param([string]$Root = 'C:/')
$ErrorActionPreference = 'Stop'

# Setup and sysprep keep a copy of their answer files; a transcript and an installer's verbose log
# hold what the first logon and the installation did.
$leftovers = @(
    'Windows/Panther/unattend*.xml'
    'Windows/Panther/Unattend/*.xml'
    'Windows/System32/Sysprep/unattend.xml'
    'Windows/Temp/setup-winrm.log'
    'Windows/Temp/cloudbase-init-install.log'
    'Users/*/AppData/Roaming/Microsoft/Windows/PowerShell/PSReadLine/*_history.txt'
)
foreach ($leftover in $leftovers) {
    Get-Item -Path (Join-Path -Path $Root -ChildPath $leftover) -Force -ErrorAction SilentlyContinue |
        Remove-Item -Force
}

$problems = @()

# What Setup scrubs reads *SENSITIVE*DATA*DELETED*; anything else in the element is a password.
$password = '(?s)<(Administrator)?Password>\s*(<Value>)?\s*(?!\*SENSITIVE\*DATA\*DELETED\*)[^<\s]'
$answerFiles = @(
    Get-ChildItem -Path $Root -Filter '*.xml' -File -Force
    foreach ($place in 'Windows/Panther', 'Windows/System32/Sysprep', 'Program Files/Cloudbase Solutions', 'ProgramData') {
        Get-ChildItem -Path (Join-Path -Path $Root -ChildPath $place) -Filter '*.xml' -File -Force -Recurse -ErrorAction SilentlyContinue
    }
)
foreach ($file in $answerFiles) {
    if ((Get-Content -Path $file.FullName -Raw -ErrorAction SilentlyContinue) -match $password) {
        $problems += "a password in $($file.FullName)"
    }
}

# Private keys are small files; the certificates' own are in the machine's store, not here.
$profiles = @('Users', 'ProgramData/ssh') | ForEach-Object { Join-Path -Path $Root -ChildPath $_ }
Get-ChildItem -Path $profiles -File -Force -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.Length -gt 0 -and $_.Length -lt 64KB } |
    Where-Object { Select-String -Path $_.FullName -Pattern 'PRIVATE KEY-----' -Quiet -ErrorAction SilentlyContinue } |
    ForEach-Object { $problems += "a private key in $($_.FullName)" }

# Only the roaming store: Windows itself writes to the local one.
$saved = Join-Path -Path $Root -ChildPath 'Users/*/AppData/Roaming/Microsoft/Credentials/*'
Get-Item -Path $saved -Force -ErrorAction SilentlyContinue |
    ForEach-Object { $problems += "a saved credential in $($_.FullName)" }

# The base logged on by itself once. The registry exists only in the image, not in the tests.
$winlogon = 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion/Winlogon'
if (Test-Path -Path $winlogon) {
    Remove-ItemProperty -Path $winlogon -Name 'DefaultPassword' -ErrorAction SilentlyContinue
    if ((Get-Item -Path $winlogon).GetValueNames() -contains 'DefaultPassword') {
        $problems += 'the automatic logon password in the registry'
    }
}

if ($problems) {
    throw "The image keeps what no release may have: $($problems -join '; ')"
}
Write-Output 'Checked: nothing of the build is left in the image'
