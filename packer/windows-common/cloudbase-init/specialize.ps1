# AD Cyber Range, plan days 14 and 15: run by Unattend.xml in sysprep's specialize pass on every clone,
# before cloudbase-init's specialize stage. A script, because a RunSynchronous command line is
# limited to 259 characters. Removes what only the build needed and replaces the build password with
# a random one nobody keeps: only cloudbase-init sets a usable password, from the clone's
# configuration drive, so a clone deployed without one stays locked (fail closed).
$ErrorActionPreference = 'Continue'

# Cleanup: these may already be gone.
Remove-NetFirewallRule -DisplayName 'WinRM over HTTPS from the controller (Packer build)' -ErrorAction SilentlyContinue
Get-ChildItem -Path 'Cert:\LocalMachine\My' |
    Where-Object { $_.Subject -like 'CN=*-BUILD' } |
    Remove-Item

# The lock must not fail open: if the random password cannot be set and confirmed, the build
# password would still work, so the account is disabled instead.
try {
    # On Windows client, sysprep's generalize disables the built-in Administrator.
    Enable-LocalUser -Name 'Administrator' -ErrorAction Stop
    $before = (Get-LocalUser -Name 'Administrator').PasswordLastSet
    $bytes = New-Object -TypeName byte[] -ArgumentList 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $password = New-Object -TypeName System.Security.SecureString
    foreach ($character in ([Convert]::ToBase64String($bytes) + 'aA1!').ToCharArray()) {
        $password.AppendChar($character)
    }
    Set-LocalUser -Name 'Administrator' -Password $password -ErrorAction Stop
    if ((Get-LocalUser -Name 'Administrator').PasswordLastSet -eq $before) {
        throw 'The Administrator password did not change.'
    }
} catch {
    Disable-LocalUser -Name 'Administrator'
    throw
}
