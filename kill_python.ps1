# Kill all Python processes
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force

# Wait for ports to release
Start-Sleep -Seconds 3

# Get the local IP
$localIP = ([System.Net.Dns]::GetHostEntry("localhost")).AddressList | Where-Object { $_.AddressFamily -eq "InterNetwork" } | Select-Object -First 1
if ($null -eq $localIP) {
    $localIP = "127.0.0.1"
}

Write-Host "Local IP: $($localIP)"
Write-Host "Starting server..."

# Change to the app directory and start
Set-Location "C:\claude-code\free_games"
python app.py
