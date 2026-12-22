$ErrorActionPreference = 'Stop'
$env:COMPOSE_PROJECT_NAME = 'documind-exploratory'
$env:AUTH_REQUIRE_EMAIL_VERIFICATION = 'true'
$composeArguments = @('compose','-p','documind-exploratory','-f','docker-compose.yml','-f','test_corpus/compose.qa.yml')
if (Test-Path 'test_corpus/recovery-fresh/run.json') { throw 'Use a new recovery output directory' }
docker @composeArguments stop worker
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
try {
    $prefix = 'recovery-' + [guid]::NewGuid().ToString('N') + '-'
    $arguments = @('-u','scripts/testing/blackbox.py','--load','--prefix',$prefix,'--limit','6','--workers','6','--output','test_corpus/recovery-fresh')
    $job = Start-Process -FilePath (Get-Command python).Source -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput 'test_corpus/recovery-fresh.log' -RedirectStandardError 'test_corpus/recovery-fresh-errors.log'
    $accepted = 0
    for ($attempt=0; $attempt -lt 15; $attempt++) {
        $accepted = @(Get-ChildItem 'test_corpus/recovery-fresh' -Filter 'katana-*.json' -ErrorAction SilentlyContinue |
            ForEach-Object { try { Get-Content -Raw $_.FullName | ConvertFrom-Json } catch {} } |
            Where-Object { $_.document_id -and $_.upload_http -eq 201 }).Count
        if ($accepted -ge 6 -or $job.HasExited) { break }
        Start-Sleep -Seconds 2
    }
    "$accepted fresh uploads returned HTTP 201 while the worker was stopped"
    Set-Content -LiteralPath 'test_corpus/recovery-pre-restart.txt' -Value $accepted
} finally {
    docker @composeArguments restart worker
}
for ($attempt=0; $attempt -lt 80 -and !$job.HasExited; $attempt++){
    Start-Sleep -Seconds 3
    $job.Refresh()
}
Get-Content test_corpus/recovery-fresh.log,test_corpus/recovery-fresh-errors.log
if (!$job.HasExited) { throw 'Recovery job had not finished' }
exit $job.ExitCode
