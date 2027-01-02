# Keeps the temperature of the milk tank of each farm. There are no tanks: the numbers are invented.
param([Parameter(Mandatory)][string]$Name)
$ErrorActionPreference = 'Stop'
$settings = Get-ItemProperty "HKLM:\SOFTWARE\Cooperative\$Name"
while ($true) {
    $read = (Get-Date).ToString('yyyy-MM-dd HH:mm')
    Import-Csv $settings.Farms | ForEach-Object {
        [pscustomobject]@{ read_at = $read; farm = $_.farm; celsius = (Get-Random -Minimum 31 -Maximum 46) / 10 }
    } | Export-Csv "$($settings.Readings).new" -NoTypeInformation -Encoding UTF8
    try {
        Move-Item "$($settings.Readings).new" $settings.Readings -Force
    } catch [IO.IOException] {
        Write-Warning 'Somebody has the file open. The next one is soon enough.'
    }
    Start-Sleep -Seconds $settings.Seconds
}
