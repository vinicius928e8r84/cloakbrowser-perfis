param(
    [string]$Out = "C:\src\chromium",
    [string]$Versao = "146.0.7680.177"
)
$ErrorActionPreference = "Stop"

if (-not (Test-Path "$Out\src")) {
    mkdir -Force $Out | Out-Null
    Push-Location $Out
    fetch --nohooks chromium
    Pop-Location
}
Push-Location "$Out\src"
gclient sync -D -r $Versao

mkdir -Force out\Release | Out-Null
Copy-Item -Force (Join-Path $PSScriptRoot "args.gn") "out\Release\args.gn"
gn gen out/Release

autoninja -C out/Release chrome chromedriver

Get-FileHash -Algorithm SHA256 "out\Release\chrome.exe", "out\Release\chrome.dll" |
    Format-Table Hash, Path
Pop-Location
