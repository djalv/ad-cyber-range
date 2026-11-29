# AD Cyber Range, plan day 14: run by Unattend.xml in sysprep's specialize pass on every clone,
# before cloudbase-init. A script, because a RunSynchronous command line is limited to 259 characters.
# Removes what only the build needed and replaces the build password with a random one nobody keeps:
# only cloudbase-init sets a usable password, from the clone's configuration drive, so a clone
# deployed without one stays locked (fail closed).
$ErrorActionPreference = 'Continue'

Remove-NetFirewallRule -DisplayName 'WinRM over HTTPS from the controller (Packer build)' -ErrorAction SilentlyContinue
Get-ChildItem -Path 'Cert:\LocalMachine\My' |
    Where-Object { $_.Subject -eq 'CN=WS2022-BUILD' } |
    Remove-Item

$bytes = New-Object -TypeName byte[] -ArgumentList 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$password = New-Object -TypeName System.Security.SecureString
foreach ($character in ([Convert]::ToBase64String($bytes) + 'aA1!').ToCharArray()) {
    $password.AppendChar($character)
}
Set-LocalUser -Name 'Administrator' -Password $password
