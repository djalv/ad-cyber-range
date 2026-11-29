# AD Cyber Range, plan day 15: before sysprep on Windows 11. Sysprep fails on an app package that was
# installed for a user but is not provisioned for every new user ("...was installed for a user, but
# not provisioned for all users"). Store updates are off from the specialize pass, so this should
# find nothing; it lists and removes whatever slipped through. Frameworks are left alone: they are
# provisioned as dependencies of provisioned apps, never by name, and cannot be removed under them.
$ErrorActionPreference = 'Stop'

$provisioned = (Get-AppxProvisionedPackage -Online).DisplayName
$userOnly = Get-AppxPackage -AllUsers |
    Where-Object { -not $_.IsFramework -and -not $_.NonRemovable -and $_.SignatureKind -eq 'Store' -and $_.Name -notin $provisioned }
foreach ($package in $userOnly) {
    Write-Output "Removing $($package.PackageFullName), installed for a user but not provisioned"
    Remove-AppxPackage -Package $package.PackageFullName -AllUsers
}
Write-Output "Per-user packages removed: $(@($userOnly).Count)"
