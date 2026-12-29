<#
.SYNOPSIS
    MineralIntel unified runner - one command from the project root.

.DESCRIPTION
    Starts, stops, tests and inspects the whole stack (FastAPI backend + Next.js
    frontend + database) without needing several terminals open.

    Every path is derived from this script's location, so it works from any
    working directory. Commands are idempotent: `dev` twice will not start two
    servers, and `stop` clears stale processes that are holding the ports.

.PARAMETER Command
    dev      Start backend + frontend, wait until both answer, then stream status. (default)
    setup    Create the venv, install backend + frontend dependencies, copy .env.
    migrate  Apply Alembic migrations and verify the schema matches the models.
    test     Run the backend test suite and build (type-check) the frontend.
    status   One-shot health report: processes, ports, endpoints, DB, record counts.
    start    Start the servers in the background and return.
    stop     Stop the servers, including anything stale holding the ports.
    logs     Tail the backend and frontend logs.
    ingest   Run a real CLI ingestion. Pass extra args after --, e.g.
             .\run.ps1 ingest -- --query "cobalt recycling" --country IN --limit 25
    extract  Extract entity mentions into document_entities. Examples:
             .\run.ps1 extract -- --seed-minerals --all   (first run)
             .\run.ps1 extract -- --all                   (normal run)
    e2e      Run the end-to-end API probe (scripts\e2e_check.py) against a
             running backend. Exercises every route group, including write
             paths that clean up after themselves. The stack must be up:
             .\run.ps1 dev -Detach; .\run.ps1 e2e

.PARAMETER Detach
    With `dev`: start the servers and return instead of blocking.

.EXAMPLE
    .\run.ps1              # start everything and block until Ctrl+C
    .\run.ps1 dev -Detach  # start in the background
    .\run.ps1 status       # is it up, and how much data is indexed?
    .\run.ps1 test         # full verification
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('dev', 'setup', 'migrate', 'test', 'status', 'start', 'stop', 'logs', 'ingest', 'extract', 'e2e', 'help')]
    [string]$Command = 'dev',

    [switch]$Detach,

    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,

    # Extra arguments forwarded verbatim to the ingestion CLI.
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = 'Stop'

$Root         = $PSScriptRoot
$BackendDir   = Join-Path $Root 'backend'
$FrontendDir  = Join-Path $Root 'frontend'
$PythonExe    = Join-Path $BackendDir '.venv\Scripts\python.exe'
$EnvFile      = Join-Path $Root '.env'
$EnvExample   = Join-Path $Root '.env.example'
$RunDir       = Join-Path $Root '.run'
$LogDir       = Join-Path $RunDir 'logs'
$BackendPid   = Join-Path $RunDir 'backend.pid'
$FrontendPid  = Join-Path $RunDir 'frontend.pid'
$BackendUrl   = "http://127.0.0.1:$BackendPort"
$FrontendUrl  = "http://localhost:$FrontendPort"

function Write-Step { param([string]$Text) Write-Host "`n==> $Text" -ForegroundColor Cyan }
function Write-Ok   { param([string]$Text) Write-Host "  [ok]   $Text" -ForegroundColor Green }
function Write-Warn { param([string]$Text) Write-Host "  [warn] $Text" -ForegroundColor Yellow }
function Write-Err  { param([string]$Text) Write-Host "  [fail] $Text" -ForegroundColor Red }
function Write-Info { param([string]$Text) Write-Host "         $Text" -ForegroundColor Gray }

function Initialize-Dirs {
    foreach ($dir in @($RunDir, $LogDir)) {
        if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    }
}

function Test-PortInUse {
    param([int]$Port)
    # 'Error' level is required: a plain Test-NetConnection prints a noisy warning.
    $null = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Get-ListenerPids {
    param([int]$Port)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) { return @() }
    return @($conns | Select-Object -ExpandProperty OwningProcess -Unique)
}

function Stop-PidTree {
    param([int]$ProcessId)
    # /T kills the tree: `next dev` and uvicorn --reload both spawn children, and
    # leaving an orphan behind is exactly what caused stale servers on port 8000.
    $null = & taskkill /PID $ProcessId /T /F 2>&1
}

function Read-PidFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return $null }
    $raw = (Get-Content $Path -Raw -ErrorAction SilentlyContinue)
    if ($raw) { return [int]$raw.Trim() }
    return $null
}

function Test-ProcessAlive {
    param($ProcessId)
    if (-not $ProcessId) { return $false }
    return [bool](Get-Process -Id $ProcessId -ErrorAction SilentlyContinue)
}

function Wait-Http {
    param([string]$Url, [int]$TimeoutSeconds = 60)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) { return $true }
        } catch {
            # 503 is a *valid* answer here: it means the API is up and the DB is not,
            # which we report honestly rather than hiding behind a generic failure.
            if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 503) { return $true }
        }
        Start-Sleep -Milliseconds 800
    }
    return $false
}

function Invoke-Native {
    <#
      Run an external executable, streaming its output, and return its exit code.

      Why this exists: with $ErrorActionPreference = 'Stop', PowerShell treats ANY
      stderr output from a native command as a terminating NativeCommandError. Alembic
      logs "INFO [alembic.runtime.migration] ..." to stderr, so a plain
      `& python -m alembic upgrade head` would abort the script even though the
      command succeeded. Redirecting stderr into the pipeline here fixes that while
      keeping 'Stop' semantics for real cmdlet errors.
    #>
    param(
        [Parameter(Mandatory)][string]$File,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory = $Root
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        Push-Location $WorkingDirectory
        try {
            & $File @Arguments 2>&1 | ForEach-Object { Write-Host "  $_" }
            return $LASTEXITCODE
        } finally {
            Pop-Location
        }
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Get-NativeOutput {
    # Capture combined stdout+stderr of a native command as text, plus exit code.
    param(
        [Parameter(Mandatory)][string]$File,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory = $Root
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        Push-Location $WorkingDirectory
        try {
            $text = (& $File @Arguments 2>&1) | Out-String
            return @{ Output = $text; ExitCode = $LASTEXITCODE }
        } finally {
            Pop-Location
        }
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Assert-Prerequisites {
    $problems = @()
    if (-not (Test-Path $EnvFile)) {
        $problems += ".env is missing. Run:  .\run.ps1 setup   (it copies .env.example)"
    }
    if (-not (Test-Path $PythonExe)) {
        $problems += "backend venv is missing at backend\.venv. Run:  .\run.ps1 setup"
    }
    if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
        $problems += "frontend dependencies are missing. Run:  .\run.ps1 setup"
    }
    if ($problems.Count -gt 0) {
        Write-Err 'prerequisites are not met:'
        foreach ($p in $problems) { Write-Info $p }
        throw 'Fix the items above, then re-run.'
    }
}

function Start-Backend {
    if (Test-PortInUse -Port $BackendPort) {
        $pids = Get-ListenerPids -Port $BackendPort
        Write-Warn "port $BackendPort is already in use (pid $($pids -join ', ')) - not starting a second backend"
        Write-Info "If it is serving stale code, run:  .\run.ps1 stop"
        return $false
    }
    Initialize-Dirs
    # cwd MUST be backend/ so `app.main:app` resolves. config.py finds the repo-root
    # .env by absolute path, so the app does not need to be launched from the root.
    $proc = Start-Process -FilePath $PythonExe `
        -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--reload', '--port', "$BackendPort") `
        -WorkingDirectory $BackendDir `
        -RedirectStandardOutput (Join-Path $LogDir 'backend.log') `
        -RedirectStandardError  (Join-Path $LogDir 'backend.err.log') `
        -WindowStyle Hidden -PassThru
    Set-Content -Path $BackendPid -Value $proc.Id -Encoding ascii
    Write-Ok "backend starting (pid $($proc.Id)) -> $BackendUrl"
    return $true
}

function Start-Frontend {
    if (Test-PortInUse -Port $FrontendPort) {
        $pids = Get-ListenerPids -Port $FrontendPort
        Write-Warn "port $FrontendPort is already in use (pid $($pids -join ', ')) - not starting a second frontend"
        Write-Info "If it is serving stale code, run:  .\run.ps1 stop"
        return $false
    }
    Initialize-Dirs
    $proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c npm run dev' `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput (Join-Path $LogDir 'frontend.log') `
        -RedirectStandardError  (Join-Path $LogDir 'frontend.err.log') `
        -WindowStyle Hidden -PassThru
    Set-Content -Path $FrontendPid -Value $proc.Id -Encoding ascii
    Write-Ok "frontend starting (pid $($proc.Id)) -> $FrontendUrl"
    return $true
}

function Stop-All {
    Write-Step 'Stopping MineralIntel'
    $stopped = 0

    foreach ($entry in @(
            @{ Name = 'backend';  Path = $BackendPid },
            @{ Name = 'frontend'; Path = $FrontendPid })) {
        $pidValue = Read-PidFile -Path $entry.Path
        if (Test-ProcessAlive $pidValue) {
            Stop-PidTree -ProcessId $pidValue
            Write-Ok "stopped $($entry.Name) (pid $pidValue)"
            $stopped++
        } elseif ($pidValue) {
            Write-Info "$($entry.Name) pid $pidValue was already gone"
        }
        Remove-Item $entry.Path -Force -ErrorAction SilentlyContinue
    }

    # Whatever still holds the port is a stale server from an earlier session - the
    # exact failure that made a "running" backend serve old code with missing routes.
    foreach ($port in @($BackendPort, $FrontendPort)) {
        foreach ($pidValue in (Get-ListenerPids -Port $port)) {
            Stop-PidTree -ProcessId $pidValue
            Write-Ok "freed port $port (killed stale pid $pidValue)"
            $stopped++
        }
    }

    if ($stopped -eq 0) { Write-Info 'nothing was running' }
}

function Invoke-Migrate {
    Assert-Prerequisites
    Write-Step 'Applying database migrations'

    $code = Invoke-Native -File $PythonExe -Arguments @('-m', 'alembic', 'upgrade', 'head') -WorkingDirectory $BackendDir
    if ($code -ne 0) { throw "alembic upgrade failed (exit $code)" }
    Write-Ok 'migrations applied'

    $result = Get-NativeOutput -File $PythonExe -Arguments @('-m', 'alembic', 'check') -WorkingDirectory $BackendDir
    if ($result.Output -match 'No new upgrade operations detected') {
        Write-Ok 'schema matches the models exactly'
    } else {
        Write-Warn 'alembic check reported pending changes - models and DB may differ'
        Write-Info $result.Output.Trim()
    }
}

function Invoke-Setup {
    Write-Step 'Setting up MineralIntel'
    Initialize-Dirs

    if (-not (Test-Path $EnvFile)) {
        Copy-Item $EnvExample $EnvFile
        Write-Ok 'created .env from .env.example'
        Write-Warn 'edit .env and fill in DATABASE_URL, OPENALEX_API_KEY and LLM_API_KEY'
        Write-Info 'Secrets stay in .env - it is gitignored. Never paste them into a chat.'
    } else {
        Write-Ok '.env already exists (left untouched)'
    }

    if (-not (Test-Path $PythonExe)) {
        Write-Step 'Creating the Python virtual environment'
        $code = Invoke-Native -File 'python' -Arguments @('-m', 'venv', (Join-Path $BackendDir '.venv'))
        if ($code -ne 0) { throw 'python -m venv failed - is Python 3.11+ on PATH?' }
        Write-Ok 'venv created'
    } else {
        Write-Ok 'backend venv already exists'
    }

    Write-Step 'Installing backend dependencies'
    # setuptools >= 68 is required for the PEP 660 editable install; the system
    # setuptools on this machine is older and fails with "missing the build_editable
    # hook" unless it is upgraded first.
    $null = Invoke-Native -File $PythonExe -Arguments @('-m', 'pip', 'install', '--upgrade', 'pip', 'setuptools', 'wheel', '--quiet')
    $code = Invoke-Native -File $PythonExe -Arguments @('-m', 'pip', 'install', '-e', '.[dev]') -WorkingDirectory $BackendDir
    if ($code -ne 0) { throw "pip install failed (exit $code)" }
    Write-Ok 'backend dependencies installed'

    if (-not (Test-Path (Join-Path $FrontendDir 'node_modules'))) {
        Write-Step 'Installing frontend dependencies'
        $code = Invoke-Native -File 'npm' -Arguments @('install') -WorkingDirectory $FrontendDir
        if ($code -ne 0) { throw "npm install failed (exit $code)" }
        Write-Ok 'frontend dependencies installed'
    } else {
        Write-Ok 'frontend dependencies already installed'
    }

    $envLocal = Join-Path $FrontendDir '.env.local'
    if (-not (Test-Path $envLocal)) {
        Set-Content -Path $envLocal -Value "NEXT_PUBLIC_API_BASE_URL=$BackendUrl" -Encoding ascii
        Write-Ok 'created frontend/.env.local'
    }

    Write-Step 'Environment verification'
    $null = Invoke-Native -File $PythonExe -Arguments @((Join-Path $Root 'scripts\verify_environment.py'))
}

function Show-Status {
    Write-Step 'MineralIntel status'

    foreach ($entry in @(
            @{ Name = 'backend';  Port = $BackendPort;  Log = $BackendPid },
            @{ Name = 'frontend'; Port = $FrontendPort; Log = $FrontendPid })) {
        $listening = Test-PortInUse -Port $entry.Port
        if ($listening) {
            $pids = (Get-ListenerPids -Port $entry.Port) -join ', '
            Write-Ok "$($entry.Name) listening on port $($entry.Port) (pid $pids)"
        } else {
            Write-Err "$($entry.Name) is not listening on port $($entry.Port)"
        }
    }

    Write-Step 'Endpoints'
    $health = $null
    try {
        $health = Invoke-RestMethod "$BackendUrl/api/v1/health" -TimeoutSec 10
        Write-Ok "/api/v1/health -> status=$($health.status) env=$($health.env)"
    } catch {
        Write-Err "/api/v1/health unreachable: $($_.Exception.Message)"
    }

    try {
        $db = Invoke-RestMethod "$BackendUrl/api/v1/health/db" -TimeoutSec 15
        if ($db.status -eq 'ok') {
            Write-Ok "/api/v1/health/db -> $($db.database) $($db.server_version)"
        } else {
            Write-Warn "/api/v1/health/db -> $($db.error_type): $($db.detail)"
        }
    } catch {
        Write-Warn "/api/v1/health/db -> $($_.Exception.Message)"
        Write-Info 'A paused Supabase project pauses here; a local Docker DB on 5433 is the offline fallback.'
    }

    if ($health) {
        try {
            $metrics = Invoke-RestMethod "$BackendUrl/api/v1/metrics" -TimeoutSec 20
            Write-Ok "indexed records: $($metrics.documents_total)  |  active sources: $($metrics.sources_active)  |  jobs: $($metrics.jobs_total)"
            $years = ($metrics.documents_by_year.PSObject.Properties | Sort-Object Name | ForEach-Object { "$($_.Name):$($_.Value)" }) -join '  '
            if ($years) { Write-Info "by year: $years" }
        } catch {
            Write-Warn "metrics unavailable: $($_.Exception.Message)"
        }
    }

    try {
        $response = Invoke-WebRequest $FrontendUrl -TimeoutSec 15 -UseBasicParsing
        Write-Ok "frontend -> $FrontendUrl (HTTP $($response.StatusCode))"
    } catch {
        Write-Err "frontend unreachable: $($_.Exception.Message)"
    }
}

function Show-Logs {
    Write-Step 'Logs'
    foreach ($file in @('backend.log', 'backend.err.log', 'frontend.log', 'frontend.err.log')) {
        $path = Join-Path $LogDir $file
        if (Test-Path $path) {
            Write-Host "`n--- $file (last 25 lines) ---" -ForegroundColor Cyan
            Get-Content $path -Tail 25
        }
    }
}

function Invoke-Tests {
    Assert-Prerequisites
    Write-Step 'Backend test suite'
    $code = Invoke-Native -File $PythonExe -Arguments @('-m', 'pytest', 'app/tests', '-q') -WorkingDirectory $BackendDir
    if ($code -ne 0) { throw "backend tests failed (exit $code)" }
    Write-Ok 'backend tests passed'

    Write-Step 'Frontend build (includes type-checking)'
    $code = Invoke-Native -File 'npm' -Arguments @('run', 'build') -WorkingDirectory $FrontendDir
    if ($code -ne 0) { throw "frontend build failed (exit $code)" }
    Write-Ok 'frontend build passed'
}

function Invoke-Ingest {
    Assert-Prerequisites
    $cliArgs = @('-m', 'app.workers.ingest')
    if ($Rest -and $Rest.Count -gt 0) {
        $cliArgs += $Rest
    } else {
        $cliArgs += @('--query', 'lithium extraction', '--country', 'IN', '--limit', '25')
    }
    Write-Step "Ingestion: $($cliArgs -join ' ')"
    $code = Invoke-Native -File $PythonExe -Arguments $cliArgs -WorkingDirectory $BackendDir
    Write-Info "exit code: $code  (0 = succeeded/partial, 1 = failed)"
}

function Invoke-Extract {
    Assert-Prerequisites
    $cliArgs = @('-m', 'app.workers.extract_entities')
    if ($Rest -and $Rest.Count -gt 0) {
        $cliArgs += $Rest
    } else {
        # A bare `extract` seeds the gazetteer and sweeps pending documents.
        $cliArgs += @('--seed-minerals', '--all')
    }
    Write-Step "Entity extraction: $($cliArgs[2..($cliArgs.Count - 1)] -join ' ')"
    $code = Invoke-Native -File $PythonExe -Arguments $cliArgs -WorkingDirectory $BackendDir
    Write-Info "exit code: $code"
}

function Invoke-E2E {
    <#
      End-to-end pass against a RUNNING stack. This is not the unit suite
      (that is `test`): it talks to real servers over real HTTP, including
      write endpoints, which create their own rows and delete them again.
    #>
    Assert-Prerequisites
    if (-not (Test-PortInUse -Port $BackendPort)) {
        Write-Err "backend is not listening on port $BackendPort - start it first:  .\run.ps1 dev -Detach"
        throw 'e2e needs a running backend'
    }
    $base = "http://127.0.0.1:$BackendPort"
    Write-Step "End-to-end API probe -> $base"
    $code = Invoke-Native -File $PythonExe -Arguments @('-u', (Join-Path $Root 'scripts\e2e_check.py'), '--base-url', $base) -WorkingDirectory $BackendDir
    if ($code -ne 0) { throw "e2e probe reported failures (exit $code)" }
    Write-Ok 'e2e probe passed'
}

function Start-Stack {
    Assert-Prerequisites
    Write-Step 'Starting MineralIntel'

    $backendStarted = Start-Backend
    $frontendStarted = Start-Frontend

    Write-Step 'Waiting for services to answer'
    if (-not (Wait-Http -Url "$BackendUrl/api/v1/health" -TimeoutSeconds 60)) {
        Write-Err 'backend did not become reachable within 60s'
        Write-Info "check the log: $LogDir\backend.err.log"
        throw 'backend failed to start'
    }
    Write-Ok 'backend is answering'
    if (-not (Wait-Http -Url $FrontendUrl -TimeoutSeconds 120)) {
        Write-Warn 'frontend is still compiling; Next.js can take a while on first run'
    } else {
        Write-Ok 'frontend is answering'
    }

    Show-Status
    Write-Host "`n  Open:  $FrontendUrl        (UI)" -ForegroundColor Green
    Write-Host "  API:   $BackendUrl/docs   (interactive API docs)" -ForegroundColor Green
    Write-Host "  Stop:  .\run.ps1 stop`n" -ForegroundColor Green
}

function Wait-Stack {
    Write-Host 'Streaming status every 15s. Press Ctrl+C to stop viewing (servers keep running).' -ForegroundColor Gray
    Write-Host 'Run .\run.ps1 stop to shut them down.' -ForegroundColor Gray
    while ($true) {
        Start-Sleep -Seconds 15
        $backendPid = Read-PidFile -Path $BackendPid
        if (-not (Test-PortInUse -Port $BackendPort)) {
            Write-Err 'backend is no longer listening - exiting watch loop'
            return
        }
        $stamp = (Get-Date).ToString('HH:mm:ss')
        try {
            $metrics = Invoke-RestMethod "$BackendUrl/api/v1/metrics" -TimeoutSec 10
            Write-Host ("[$stamp] up | records={0} sources={1} jobs={2}" -f $metrics.documents_total, $metrics.sources_active, $metrics.jobs_total) -ForegroundColor Gray
        } catch {
            Write-Host "[$stamp] backend listing but not answering metrics" -ForegroundColor Yellow
        }
    }
}

switch ($Command) {
    'help'    { Get-Help $PSCommandPath -Detailed }
    'setup'   { Invoke-Setup }
    'migrate' { Invoke-Migrate }
    'test'    { Invoke-Tests }
    'status'  { Show-Status }
    'logs'    { Show-Logs }
    'ingest'  { Invoke-Ingest }
    'extract' { Invoke-Extract }
    'e2e'     { Invoke-E2E }
    'stop'    { Stop-All }
    'start'   { Start-Stack }
    'dev' {
        Start-Stack
        if (-not $Detach) { Wait-Stack }
    }
}