# Plans the rounds on which the tankers collect the milk of the next morning. It was written to be started in a
# window and left alone: it plans, waits and plans again, with what the farms have reported by then.
param([Parameter(Mandatory)][string]$Name)
$ErrorActionPreference = 'Stop'
$settings = Get-ItemProperty "HKLM:\SOFTWARE\Cooperative\$Name"
while ($true) {
    $day = (Get-Date).AddDays(1).ToString('yyyy-MM-dd')
    $round = 1
    $stop = 0
    $load = 0
    $plan = foreach ($farm in Import-Csv $settings.Farms | Sort-Object district, farm) {
        $liters = [int]$farm.liters
        if ($load + $liters -gt $settings.TankerLiters) {
            $round++
            $stop = 0
            $load = 0
        }
        $stop++
        $load += $liters
        [pscustomobject]@{ day = $day; round = $round; stop = $stop; farm = $farm.farm; liters = $liters }
    }
    $plan | Export-Csv "$($settings.Plan).new" -NoTypeInformation -Encoding UTF8
    try {
        Move-Item "$($settings.Plan).new" $settings.Plan -Force
    } catch [IO.IOException] {
        Write-Warning 'Somebody has the file open. The next one is soon enough.'
    }
    Start-Sleep -Seconds $settings.Seconds
}
