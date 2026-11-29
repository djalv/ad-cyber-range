# AD Cyber Range, plan days 13 and 15: the first logon of a Windows build (Server or client), run by
# autounattend.xml. Installs the VirtIO drivers and the QEMU guest agent (Packer finds the VM's
# address through it), turns IPv6 off (the lab is IPv4-only), and opens WinRM over HTTPS to
# ${allowed_from} only.
# A Packer template: the address is filled in at build time. Log: C:\Windows\Temp\setup-winrm.log
$ErrorActionPreference = 'Stop'
Start-Transcript -Path 'C:\Windows\Temp\setup-winrm.log'

# First, before anything can bring the network up: WinRM over HTTP stays closed (autounattend.xml
# already closed it in the specialize pass; this makes sure).
Get-NetFirewallRule -DisplayGroup 'Windows Remote Management' | Disable-NetFirewallRule

$virtio = Get-PSDrive -PSProvider FileSystem |
    Where-Object { Test-Path -Path (Join-Path -Path $_.Root -ChildPath 'virtio-win-gt-x64.msi') } |
    Select-Object -First 1
if (-not $virtio) {
    throw 'The virtio-win CD is not attached.'
}
foreach ($msi in 'virtio-win-gt-x64.msi', 'guest-agent\qemu-ga-x86_64.msi') {
    $installer = Join-Path -Path $virtio.Root -ChildPath $msi
    $msiexec = @{
        FilePath     = 'msiexec.exe'
        ArgumentList = '/i', "`"$installer`"", '/qn', '/norestart'
        Wait         = $true
        PassThru     = $true
    }
    $run = Start-Process @msiexec
    if ($run.ExitCode -notin 0, 3010) {
        throw "$msi failed with exit code $($run.ExitCode)."
    }
}

# The network comes up once NetKVM is installed; WinRM refuses a "Public" network.
$deadline = (Get-Date).AddMinutes(2)
while (-not (Get-NetConnectionProfile -ErrorAction SilentlyContinue)) {
    if ((Get-Date) -gt $deadline) {
        throw 'No network after installing the VirtIO drivers.'
    }
    Start-Sleep -Seconds 5
}
Get-NetAdapter | Disable-NetAdapterBinding -ComponentID 'ms_tcpip6'
Get-NetConnectionProfile | Set-NetConnectionProfile -NetworkCategory Private

# Windows Server runs WinRM by default; Windows client leaves the service stopped.
Set-Service -Name WinRM -StartupType Automatic
Start-Service -Name WinRM

# The HTTPS listener's certificate is self-signed and lives only for the build (specialize.ps1
# removes it from every clone); Packer authenticates with Basic, which TLS protects.
$certificate = New-SelfSignedCertificate -DnsName $env:COMPUTERNAME -CertStoreLocation 'Cert:\LocalMachine\My'
$listener = @{
    Path                  = 'WSMan:\localhost\Listener'
    Transport             = 'HTTPS'
    Address               = '*'
    CertificateThumbPrint = $certificate.Thumbprint
    Force                 = $true
}
New-Item @listener | Out-Null
Set-Item -Path 'WSMan:\localhost\Service\Auth\Basic' -Value $true
$rule = @{
    DisplayName   = 'WinRM over HTTPS from the controller (Packer build)'
    Direction     = 'Inbound'
    Protocol      = 'TCP'
    LocalPort     = 5986
    RemoteAddress = '${allowed_from}'
    Action        = 'Allow'
}
New-NetFirewallRule @rule | Out-Null

Stop-Transcript
