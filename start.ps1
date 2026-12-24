param([switch]$Open, [switch]$SyncOnly, [switch]$StopServer, [switch]$Status,
      [ValidateRange(1,65535)][int]$Port=8765)
$ErrorActionPreference = 'Stop'
$serverFile = Join-Path $PSScriptRoot 'server.py'
$url = "http://127.0.0.1:$Port/"
if ($StopServer -or $Status) {
    # Only match this folder's server and this port, never an arbitrary listener.
    $signature = '\s-B -X utf8 "?' + [regex]::Escape($serverFile) + '"? --port ' + $Port + '(?: --open)?$'
    $matchesHere = @(Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match $signature })
    if ($matchesHere.Count -eq 0) {
        Write-Output "This project has no active server at $url"
        exit 0
    }
    if ($matchesHere.Count -ne 1) { throw 'Cannot identify a single server. No process was stopped.' }
    $serverId = $matchesHere[0].ProcessId
    Write-Output "Local server $url (PID $serverId)"
    if ($StopServer) {
        $process = Get-Process -Id $serverId
        if ($process.ProcessName -ne 'python' -or
            [Math]::Abs(($process.StartTime - $matchesHere[0].CreationDate).TotalSeconds) -gt 1) {
            throw 'Server identity changed. No process was stopped.'
        }
        Stop-Process -InputObject $process
        Write-Output 'Stopped the local server.'
    }
    exit 0
}
if ($Open -and -not $SyncOnly) {
    # Reopen an existing session without starting a second API client.
    $ready = $false
    try {
        $page = Invoke-WebRequest -UseBasicParsing -Uri $url -MaximumRedirection 0 -TimeoutSec 3
        $ready = $page.Content.Contains('id="bootstrap"') -and $page.Content.Contains('/static/app.mjs')
    } catch { }
    if ($ready) {
        Start-Process -FilePath $url
        exit 0
    }
}
$keyPath = Join-Path $PSScriptRoot '..\..\work\genrank.key.dpapi'
$previous = $env:GENRANK_API_KEY
$secret = $null
try {
    if (-not $previous -and (Test-Path -LiteralPath $keyPath)) {
        try {
            $secret = (Get-Content -LiteralPath $keyPath -Raw).Trim() | ConvertTo-SecureString
            $env:GENRANK_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
        } catch { Write-Warning 'Could not read local key. Using saved data.' }
    }
    $params = @('-B','-X','utf8',$serverFile,'--port',"$Port")
    if ($Open) { $params += '--open' }
    if ($SyncOnly) { $params += '--sync-only' }
    & python.exe @params
    $code = $LASTEXITCODE
} finally {
    $env:GENRANK_API_KEY = $previous
    if ($null -ne $secret) { $secret.Dispose() }
}
exit $code
