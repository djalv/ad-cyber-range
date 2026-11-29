# AD Cyber Range, plan day 14: generalize the release build with the answer file that runs
# cloudbase-init on every clone. Sysprep quits instead of shutting down: Packer then stops the VM
# through the guest agent and converts it to a template.
$ErrorActionPreference = 'Stop'

$unattend = 'C:\Program Files\Cloudbase Solutions\Cloudbase-Init\conf\Unattend.xml'
$sysprep = @{
    FilePath     = Join-Path -Path $env:SystemRoot -ChildPath 'System32\Sysprep\Sysprep.exe'
    ArgumentList = '/generalize', '/oobe', '/quit', "/unattend:`"$unattend`""
    Wait         = $true
    PassThru     = $true
}
$run = Start-Process @sysprep

$state = (Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Setup\State').ImageState
if ($state -ne 'IMAGE_STATE_GENERALIZE_RESEAL_TO_OOBE') {
    Get-Content -Path (Join-Path -Path $env:SystemRoot -ChildPath 'System32\Sysprep\Panther\setuperr.log')
    throw "Sysprep exited with $($run.ExitCode) and left the image in $state."
}
Write-Output "Generalized: $state"
