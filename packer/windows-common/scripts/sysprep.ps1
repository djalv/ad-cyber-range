# AD Cyber Range, plan day 14: generalize the release build with the answer file that runs
# cloudbase-init on every clone. Sysprep quits instead of shutting down: Packer then stops the VM
# through the guest agent and converts it to a template.
$ErrorActionPreference = 'Stop'

# Sysprep cannot parse an /unattend path with spaces, even quoted, and without /quiet it waits on
# an invisible error dialog: copy the answer file next to it first.
$sysprepDir = Join-Path -Path $env:SystemRoot -ChildPath 'System32\Sysprep'
$unattend = Join-Path -Path $sysprepDir -ChildPath 'unattend.xml'
Copy-Item -Path 'C:\Program Files\Cloudbase Solutions\Cloudbase-Init\conf\Unattend.xml' -Destination $unattend -Force

$sysprep = @{
    FilePath     = Join-Path -Path $sysprepDir -ChildPath 'Sysprep.exe'
    ArgumentList = '/generalize', '/oobe', '/quit', '/quiet', "/unattend:$unattend"
    Wait         = $true
    PassThru     = $true
}
$run = Start-Process @sysprep

$state = (Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Setup\State').ImageState
if ($state -ne 'IMAGE_STATE_GENERALIZE_RESEAL_TO_OOBE') {
    Get-Content -Path (Join-Path -Path $sysprepDir -ChildPath 'Panther\setuperr.log')
    throw "Sysprep exited with $($run.ExitCode) and left the image in $state."
}
Write-Output "Generalized: $state"
