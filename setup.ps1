<#
.SYNOPSIS
    One-file setup and launcher for the complete Seventh Sense main-branch stack.
.DESCRIPTION
    Installs desktop dependencies, prepares the backend and both dashboards,
    builds Android phone/watch APKs when the Android toolchain is available,
    creates a network-specific Arduino App Lab package, opens the Windows
    firewall for device telemetry, and starts the backend plus primary dashboard.

    Safe to re-run. Project dependencies stay inside the repository.
.PARAMETER NoStart
    Prepare everything without starting the backend or dashboard.
.PARAMETER SkipAndroid
    Skip phone and watch APK builds.
.PARAMETER RunTests
    Run the backend, RB3, and primary-dashboard checks after installation.
.PARAMETER Stop
    Stop processes previously launched by this file.
.PARAMETER CheckOnly
    Validate prerequisites and repository layout without changing anything.
.PARAMETER LanIp
    Override the automatically detected laptop LAN address used by Wi-Fi devices.
.PARAMETER NoAutoInstall
    Do not use winget to install missing Python or Node.js prerequisites.
.PARAMETER SkipFirewall
    Do not create the inbound TCP 8420 Windows Firewall rule.
#>

[CmdletBinding()]
param(
    [switch]$NoStart,
    [switch]$SkipAndroid,
    [switch]$RunTests,
    [switch]$Stop,
    [switch]$CheckOnly,
    [string]$LanIp = "",
    [switch]$NoAutoInstall,
    [switch]$SkipFirewall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "apps\windows-control-surface\backend"
$OperatorDashboardDir = Join-Path $RepoRoot "apps\windows-control-surface"
$PrimaryDashboardDir = Join-Path $RepoRoot "apps\seventh-sense-experience"
$AndroidDir = Join-Path $RepoRoot "android"
$ArduinoSourceDir = Join-Path $RepoRoot "firmware\arduino-unoq\apps\seventh-sense-sensors"
$SetupArtifactDir = Join-Path $RepoRoot "artifacts\setup"
$RuntimeDir = Join-Path $RepoRoot "artifacts\runtime"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "== $Message ==" -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Write-Note([string]$Message) {
    Write-Host "  [NOTE] $Message" -ForegroundColor Yellow
}

function Assert-RepositoryLayout {
    $RequiredPaths = @(
        (Join-Path $BackendDir "pyproject.toml"),
        (Join-Path $PrimaryDashboardDir "package.json"),
        (Join-Path $OperatorDashboardDir "package.json"),
        (Join-Path $AndroidDir "gradlew.bat"),
        (Join-Path $ArduinoSourceDir "app.yaml"),
        (Join-Path $RepoRoot "apps\rb3-vision-context\device\rb3_wifi_service.py")
    )
    foreach ($RequiredPath in $RequiredPaths) {
        if (-not (Test-Path -LiteralPath $RequiredPath -PathType Leaf)) {
            throw "Repository is incomplete; missing $RequiredPath"
        }
    }
}

function Assert-RepositoryPathLength {
    # Some Windows Python wheels still contain deeply nested native-library paths.
    # Fail early with a useful remedy instead of surfacing a cryptic pip ENOENT.
    if ($RepoRoot.Length -gt 90) {
        throw "The repository path is too long for some Windows ML dependencies ($($RepoRoot.Length) characters). Move it to a shorter location such as C:\src\cognitive-clone, then rerun setup.ps1."
    }
}

function Refresh-ProcessPath {
    $MachinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$MachinePath;$UserPath"
}

function Resolve-RequiredCommand(
    [string]$Name,
    [string]$WingetId,
    [string]$FriendlyName
) {
    $Resolved = Get-Command $Name -ErrorAction SilentlyContinue
    if ($Resolved) { return $Resolved.Source }
    if ($CheckOnly -or $NoAutoInstall) {
        throw "$FriendlyName is required but '$Name' is not on PATH."
    }
    $Winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $Winget) {
        throw "$FriendlyName is missing and winget is unavailable. Install it, then rerun setup.ps1."
    }
    Write-Note "$FriendlyName is missing; installing $WingetId with winget."
    & $Winget.Source install --id $WingetId --exact --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget failed while installing $FriendlyName (exit $LASTEXITCODE)." }
    Refresh-ProcessPath
    $Resolved = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $Resolved) {
        throw "$FriendlyName was installed, but this terminal cannot find it yet. Reopen PowerShell and rerun setup.ps1."
    }
    return $Resolved.Source
}

function Get-ToolVersion([string]$CommandPath, [string[]]$Arguments) {
    $VersionText = (& $CommandPath @Arguments 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Unable to run $CommandPath $($Arguments -join ' ')" }
    $VersionMatch = [regex]::Match($VersionText, "(\d+\.\d+(?:\.\d+)?)")
    if (-not $VersionMatch.Success) { throw "Could not parse a version from: $VersionText" }
    return [pscustomobject]@{
        Text = $VersionText
        Version = [version]$VersionMatch.Groups[1].Value
    }
}

function Get-LanAddress {
    if (-not [string]::IsNullOrWhiteSpace($LanIp)) {
        $Parsed = $null
        if (-not [Net.IPAddress]::TryParse($LanIp, [ref]$Parsed) -or $Parsed.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
            throw "-LanIp must be a valid IPv4 address."
        }
        return $LanIp
    }
    $Candidates = foreach ($Adapter in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($Adapter.OperationalStatus -ne [Net.NetworkInformation.OperationalStatus]::Up) { continue }
        if ($Adapter.NetworkInterfaceType -in @(
            [Net.NetworkInformation.NetworkInterfaceType]::Loopback,
            [Net.NetworkInformation.NetworkInterfaceType]::Tunnel
        )) { continue }
        $Properties = $Adapter.GetIPProperties()
        $HasGateway = @($Properties.GatewayAddresses | Where-Object {
            $_.Address.AddressFamily -eq [Net.Sockets.AddressFamily]::InterNetwork -and $_.Address.ToString() -ne "0.0.0.0"
        }).Count -gt 0
        if (-not $HasGateway) { continue }
        foreach ($AddressInfo in $Properties.UnicastAddresses) {
            if ($AddressInfo.Address.AddressFamily -eq [Net.Sockets.AddressFamily]::InterNetwork) {
                [pscustomobject]@{
                    Address = $AddressInfo.Address.ToString()
                    IsWifi = $Adapter.NetworkInterfaceType -eq [Net.NetworkInformation.NetworkInterfaceType]::Wireless80211
                }
            }
        }
    }
    $Selected = $Candidates | Sort-Object IsWifi -Descending | Select-Object -First 1
    if (-not $Selected) { throw "No active LAN IPv4 address was found. Connect the laptop to Wi-Fi or pass -LanIp." }
    return $Selected.Address
}

function Write-Utf8NoBom([string]$Path, [string[]]$Lines) {
    $Utf8NoBom = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllLines($Path, $Lines, $Utf8NoBom)
}

function Set-EnvSetting([string]$Path, [string]$Key, [string]$Value) {
    [string[]]$Lines = @()
    if (Test-Path -LiteralPath $Path) {
        $Lines = @(Get-Content -LiteralPath $Path)
    }
    $Pattern = "^$([regex]::Escape($Key))="
    $Updated = $false
    for ($Index = 0; $Index -lt $Lines.Count; $Index++) {
        if ($Lines[$Index] -match $Pattern) {
            $Lines[$Index] = "$Key=$Value"
            $Updated = $true
        }
    }
    if (-not $Updated) { $Lines += "$Key=$Value" }
    Write-Utf8NoBom $Path $Lines
}

function Install-NpmProject(
    [string]$ProjectDir,
    [string]$Label,
    [string]$NpmCommand,
    [string]$NodeCommand
) {
    Write-Step "$Label dependencies"
    $NpmCache = Join-Path $RepoRoot "artifacts\npm-cache"
    New-Item -ItemType Directory -Path $NpmCache -Force | Out-Null
    $PackageLock = Join-Path $ProjectDir "package-lock.json"
    $InstallMarker = Join-Path $ProjectDir "node_modules\.seventh-sense-lock-hash"
    $ExpectedHash = (Get-FileHash -LiteralPath $PackageLock -Algorithm SHA256).Hash
    if (Test-Path -LiteralPath $InstallMarker) {
        $InstalledHash = (Get-Content -LiteralPath $InstallMarker -Raw).Trim()
        if ($InstalledHash -eq $ExpectedHash) {
            Write-Ok "$Label dependencies already match package-lock.json"
            return
        }
    }
    Push-Location $ProjectDir
    try {
        $NodeArch = (& $NodeCommand -p "process.arch").Trim()
        $HasWorkerd = Select-String -LiteralPath $PackageLock -Pattern '"node_modules/workerd"' -Quiet
        $RunningOnWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
        if ($RunningOnWindows -and $NodeArch -eq "arm64" -and $HasWorkerd) {
            Write-Note "$Label includes Cloudflare workerd, which has no Windows ARM64 binary; installing local-dashboard dependencies without package lifecycle scripts."
            & $NpmCommand ci --ignore-scripts --no-audit --no-fund --cache $NpmCache
            if ($LASTEXITCODE -eq 0) {
                & $NodeCommand (Join-Path $ProjectDir "node_modules\esbuild\install.js")
            }
        } else {
            & $NpmCommand ci --no-audit --no-fund --cache $NpmCache
        }
        if ($LASTEXITCODE -ne 0) { throw "npm dependency installation failed for $Label." }
    } finally { Pop-Location }
    Set-Content -LiteralPath $InstallMarker -Value $ExpectedHash -Encoding ASCII
    Write-Ok "$Label dependencies installed"
}

function New-ArduinoPackage([string]$DetectedLanIp) {
    Write-Step "Arduino UNO Q package"
    New-Item -ItemType Directory -Path $SetupArtifactDir -Force | Out-Null
    $StageRoot = Join-Path $SetupArtifactDir "arduino-package"
    $SafeArtifactRoot = [IO.Path]::GetFullPath($SetupArtifactDir).TrimEnd('\') + '\'
    $SafeStageRoot = [IO.Path]::GetFullPath($StageRoot)
    if (-not $SafeStageRoot.StartsWith($SafeArtifactRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to reset an Arduino staging path outside artifacts/setup."
    }
    if (Test-Path -LiteralPath $SafeStageRoot) { [IO.Directory]::Delete($SafeStageRoot, $true) }
    $PackageRoot = Join-Path $SafeStageRoot "seventh-sense-sensors"
    New-Item -ItemType Directory -Path (Join-Path $PackageRoot "python") -Force | Out-Null
    New-Item -ItemType Directory -Path (Join-Path $PackageRoot "sketch") -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $ArduinoSourceDir "app.yaml") -Destination $PackageRoot
    Copy-Item -LiteralPath (Join-Path $ArduinoSourceDir "README.md") -Destination $PackageRoot
    Copy-Item -LiteralPath (Join-Path $ArduinoSourceDir "python\main.py") -Destination (Join-Path $PackageRoot "python\main.py")
    Copy-Item -LiteralPath (Join-Path $ArduinoSourceDir "sketch\sketch.ino") -Destination (Join-Path $PackageRoot "sketch\sketch.ino")
    Copy-Item -LiteralPath (Join-Path $ArduinoSourceDir "sketch\sketch.yaml") -Destination (Join-Path $PackageRoot "sketch\sketch.yaml")
    $StagedPython = Join-Path $PackageRoot "python\main.py"
    $PythonText = Get-Content -LiteralPath $StagedPython -Raw
    $PythonText = [regex]::Replace($PythonText, "http://(?:\d{1,3}\.){3}\d{1,3}:8420", "http://$DetectedLanIp`:8420")
    [IO.File]::WriteAllText($StagedPython, $PythonText, [Text.UTF8Encoding]::new($false))
    $StagedReadme = Join-Path $PackageRoot "README.md"
    $ReadmeText = Get-Content -LiteralPath $StagedReadme -Raw
    $ReadmeText = [regex]::Replace($ReadmeText, "(?:\d{1,3}\.){3}\d{1,3}:8420", "$DetectedLanIp`:8420")
    $ReadmeText = [regex]::Replace($ReadmeText, "http://(?:\d{1,3}\.){3}\d{1,3}:4177", "http://$DetectedLanIp`:4177")
    [IO.File]::WriteAllText($StagedReadme, $ReadmeText, [Text.UTF8Encoding]::new($false))
    $PackagePath = Join-Path $SetupArtifactDir "seventh-sense-sensors-demo-ready-over-wifi.zip"
    Compress-Archive -LiteralPath $PackageRoot -DestinationPath $PackagePath -Force
    Write-Ok "Created $PackagePath"
    return $PackagePath
}

function Test-Http([string]$Url) {
    try {
        $Response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return $Response.StatusCode -ge 200 -and $Response.StatusCode -lt 500
    } catch { return $false }
}

function Wait-Http([string]$Url, [int]$Seconds) {
    $Deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
    while ([DateTime]::UtcNow -lt $Deadline) {
        if (Test-Http $Url) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Stop-ManagedProcesses {
    Write-Step "Stopping Seventh Sense"
    foreach ($Name in @("backend", "dashboard")) {
        $PidPath = Join-Path $RuntimeDir "$Name.pid"
        if (-not (Test-Path -LiteralPath $PidPath)) { continue }
        $SavedPid = (Get-Content -LiteralPath $PidPath -Raw).Trim()
        if ($SavedPid -match "^\d+$" -and (Get-Process -Id ([int]$SavedPid) -ErrorAction SilentlyContinue)) {
            & taskkill.exe /PID $SavedPid /T /F | Out-Null
            Write-Ok "Stopped $Name (PID $SavedPid)"
        }
        Remove-Item -LiteralPath $PidPath -Force -ErrorAction SilentlyContinue
    }
}

function Add-BackendFirewallRule {
    if ($SkipFirewall -or $CheckOnly) { return }
    Write-Step "Windows Firewall"
    $RuleName = "Seventh Sense Backend 8420"
    $ExistingRule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
    if ($ExistingRule) {
        Write-Ok "Inbound TCP 8420 rule already exists"
        return
    }
    $CurrentIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $Principal = [Security.Principal.WindowsPrincipal]::new($CurrentIdentity)
    $IsAdministrator = $Principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if ($IsAdministrator) {
        New-NetFirewallRule -DisplayName $RuleName -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8420 -Profile Any | Out-Null
        Write-Ok "Allowed inbound TCP 8420"
        return
    }
    Write-Note "Windows will request approval once to allow device traffic on TCP 8420."
    $FirewallProcess = Start-Process -FilePath "netsh.exe" -Verb RunAs -Wait -PassThru -ArgumentList @(
        "advfirewall", "firewall", "add", "rule", "name=$RuleName", "dir=in", "action=allow", "protocol=TCP", "localport=8420"
    )
    if ($FirewallProcess.ExitCode -ne 0) {
        Write-Note "Firewall rule was not created. Devices may be unable to reach the backend."
    } else { Write-Ok "Allowed inbound TCP 8420" }
}

Assert-RepositoryLayout
Assert-RepositoryPathLength
if ($Stop) {
    Stop-ManagedProcesses
    exit 0
}

Write-Step "Prerequisites"
$PythonCommand = Resolve-RequiredCommand "python.exe" "Python.Python.3.11" "Python 3.11+"
$PythonVersion = Get-ToolVersion $PythonCommand @("--version")
if ($PythonVersion.Version -lt [version]"3.11") { throw "Python 3.11 or newer is required; found $($PythonVersion.Text)." }
Write-Ok $PythonVersion.Text
$NodeCommand = Resolve-RequiredCommand "node.exe" "OpenJS.NodeJS.LTS" "Node.js 22.13+"
$NodeVersion = Get-ToolVersion $NodeCommand @("--version")
if ($NodeVersion.Version -lt [version]"22.13") { throw "Node.js 22.13 or newer is required; found $($NodeVersion.Text)." }
Write-Ok "Node.js $($NodeVersion.Version)"
$NpmResolved = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NpmResolved) { throw "npm.cmd was not installed with Node.js." }
$NpmCommand = $NpmResolved.Source
$DetectedLanIp = Get-LanAddress
Write-Ok "Laptop LAN address: $DetectedLanIp"

if ($CheckOnly) {
    $JavaState = if (Get-Command java.exe -ErrorAction SilentlyContinue) { "available" } else { "not installed (Android build optional)" }
    Write-Ok "Repository layout is complete"
    Write-Note "Java/Android toolchain: $JavaState"
    Write-Host ""
    Write-Host "Check complete. No files or processes were changed." -ForegroundColor Green
    exit 0
}

if ((Test-Path -LiteralPath (Join-Path $RuntimeDir "backend.pid")) -or
    (Test-Path -LiteralPath (Join-Path $RuntimeDir "dashboard.pid"))) {
    Stop-ManagedProcesses
}

Write-Step "Python backend"
$BackendPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $BackendPython)) {
    & $PythonCommand -m venv (Join-Path $BackendDir ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Python virtual environment creation failed." }
}
Push-Location $BackendDir
try {
    & $BackendPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
    & $BackendPython -m pip install -e ".[dev]"
    if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }
} finally { Pop-Location }
$BackendEnv = Join-Path $BackendDir ".env"
Set-EnvSetting $BackendEnv "SEVENTH_SENSE_HOST" "0.0.0.0"
Set-EnvSetting $BackendEnv "SEVENTH_SENSE_PORT" "8420"
$CorsJson = '["http://localhost:4177","http://127.0.0.1:4177","http://' + $DetectedLanIp + ':4177"]'
Set-EnvSetting $BackendEnv "SEVENTH_SENSE_CORS_ALLOW_ORIGINS" $CorsJson
Write-Ok "Backend environment configured for local Wi-Fi devices"

Install-NpmProject $PrimaryDashboardDir "Primary experience dashboard" $NpmCommand $NodeCommand
Install-NpmProject $OperatorDashboardDir "Developer control surface" $NpmCommand $NodeCommand

if (-not $SkipAndroid) {
    Write-Step "Android phone and Watch apps"
    $JavaCommand = Get-Command java.exe -ErrorAction SilentlyContinue
    $HasAndroidSdk = (Test-Path -LiteralPath (Join-Path $AndroidDir "local.properties")) -or $env:ANDROID_HOME -or $env:ANDROID_SDK_ROOT
    if (-not $JavaCommand -or -not $HasAndroidSdk) {
        Write-Note "Android build skipped: install Android Studio/JDK and configure android/local.properties, then rerun setup.ps1."
    } else {
        Push-Location $AndroidDir
        try {
            & .\gradlew.bat :app:assembleDebug :watch-app:assembleDebug
            if ($LASTEXITCODE -ne 0) { throw "Android phone/watch build failed." }
        } finally { Pop-Location }
        Write-Ok "Phone and Watch APKs built"
    }
}

$ArduinoPackagePath = New-ArduinoPackage $DetectedLanIp
$EndpointSummary = @(
    "Seventh Sense device endpoints",
    "Laptop: $DetectedLanIp",
    "Backend: http://$DetectedLanIp`:8420",
    "Watch: ws://$DetectedLanIp`:8420/api/v1/devices/watch/ws",
    "RB3: ws://$DetectedLanIp`:8420/api/v1/devices/rb3/ws",
    "Phone: ws://$DetectedLanIp`:8420/api/v1/devices/phone/ws",
    "Arduino telemetry: http://$DetectedLanIp`:8420/api/v1/signals/batch",
    "Arduino package: $ArduinoPackagePath"
)
Write-Utf8NoBom (Join-Path $SetupArtifactDir "device-endpoints.txt") $EndpointSummary
Add-BackendFirewallRule

if ($RunTests) {
    Write-Step "Validation"
    Push-Location $BackendDir
    try {
        & $BackendPython -m pytest -q
        if ($LASTEXITCODE -ne 0) { throw "Backend tests failed." }
    } finally { Pop-Location }
    Push-Location (Join-Path $RepoRoot "apps\rb3-vision-context")
    try {
        & $BackendPython -m pytest -q tests\test_rb3_wifi_service.py
        if ($LASTEXITCODE -ne 0) { throw "RB3 tests failed." }
    } finally { Pop-Location }
    Push-Location $PrimaryDashboardDir
    try {
        & $NpmCommand test
        if ($LASTEXITCODE -ne 0) { throw "Dashboard tests failed." }
        & $NpmCommand run typecheck
        if ($LASTEXITCODE -ne 0) { throw "Dashboard typecheck failed." }
        & $NpmCommand run lint
        if ($LASTEXITCODE -ne 0) { throw "Dashboard lint failed." }
    } finally { Pop-Location }
    Write-Ok "Validation passed"
}

if (-not $NoStart) {
    Write-Step "Starting Seventh Sense"
    New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null
    if (Test-Http "http://127.0.0.1:8420/health") {
        Write-Ok "Backend is already running"
    } else {
        $BackendProcess = Start-Process -FilePath $BackendPython -ArgumentList @("-m", "app.cli", "serve", "--host", "0.0.0.0", "--port", "8420") -WorkingDirectory $BackendDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $RuntimeDir "backend.out.log") -RedirectStandardError (Join-Path $RuntimeDir "backend.err.log") -PassThru
        Set-Content -LiteralPath (Join-Path $RuntimeDir "backend.pid") -Value $BackendProcess.Id
        if (-not (Wait-Http "http://127.0.0.1:8420/health" 30)) { throw "Backend did not become healthy. See artifacts/runtime/backend.err.log." }
        Write-Ok "Backend started (PID $($BackendProcess.Id))"
    }
    if (Test-Http "http://127.0.0.1:4177") {
        Write-Ok "Primary dashboard is already running"
    } else {
        $DashboardProcess = Start-Process -FilePath "cmd.exe" -ArgumentList @("/d", "/c", "npm.cmd run dev:local -- --host 0.0.0.0") -WorkingDirectory $PrimaryDashboardDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $RuntimeDir "dashboard.out.log") -RedirectStandardError (Join-Path $RuntimeDir "dashboard.err.log") -PassThru
        Set-Content -LiteralPath (Join-Path $RuntimeDir "dashboard.pid") -Value $DashboardProcess.Id
        if (-not (Wait-Http "http://127.0.0.1:4177" 30)) { throw "Dashboard did not become ready. See artifacts/runtime/dashboard.err.log." }
        Write-Ok "Primary dashboard started (PID $($DashboardProcess.Id))"
    }
    Start-Process "http://127.0.0.1:4177"
}

Write-Host ""
Write-Host "Seventh Sense is ready." -ForegroundColor Green
Write-Host "  Dashboard: http://127.0.0.1:4177"
Write-Host "  API:       http://127.0.0.1:8420/docs"
Write-Host "  LAN host:  $DetectedLanIp`:8420"
Write-Host "  Arduino:   $ArduinoPackagePath"
Write-Host ""
Write-Host "Physical devices must join the same Wi-Fi and approve their OS permissions once."
Write-Host "Run '.\setup.ps1 -Stop' to stop processes launched by this file."
