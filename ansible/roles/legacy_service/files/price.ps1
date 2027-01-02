# Answers whoever asks with the day and the price of a liter of milk, in one line.
param([Parameter(Mandatory)][string]$Name)
$ErrorActionPreference = 'Stop'
$settings = Get-ItemProperty "HKLM:\SOFTWARE\Cooperative\$Name"
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Any, $settings.Port)
$listener.Start()
while ($true) {
    $client = $listener.AcceptTcpClient()
    try {
        $line = "$((Get-Date).ToString('yyyy-MM-dd'));$($settings.CentsPerLiter)`r`n"
        $bytes = [Text.Encoding]::ASCII.GetBytes($line)
        $client.GetStream().Write($bytes, 0, $bytes.Length)
    } catch [IO.IOException] {
        Write-Warning 'Somebody asked and did not wait for the answer.'
    } finally {
        $client.Dispose()
    }
}
