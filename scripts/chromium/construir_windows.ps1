param(
    [string]$Pasta = $(if ($env:CHROMIUM_PASTA) { $env:CHROMIUM_PASTA } else { "C:\src\chromium" })
)

$ErrorActionPreference = "Stop"
$Alvo = "windows-x64"
$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Python = (Get-Command python -ErrorAction Stop).Source
$EnderecoDepotTools = "https://chromium.googlesource.com/chromium/tools/depot_tools.git"
$EnderecoChromium = "https://chromium.googlesource.com/chromium/src.git"

function Rodar {
    $Programa, $Resto = $args
    & $Programa @Resto
    if ($LASTEXITCODE -ne 0) { throw "Parei: '$Programa $($Resto -join ' ')' terminou com o código $LASTEXITCODE." }
}

function Receita {
    Push-Location $Repo
    try { Rodar $Python -m scripts.chromium.receita @args } finally { Pop-Location }
}

$Versao = Receita valor chromium
$DepotFixo = Receita valor depot_tools
$PastaCheia = [System.IO.Path]::GetFullPath($Pasta)
if ($PastaCheia.StartsWith($Repo, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Parei: a pasta do build ($PastaCheia) fica dentro do repo. Escolha outra com -Pasta; o checkout tem dezenas de GB."
}
New-Item -ItemType Directory -Force $PastaCheia | Out-Null
Write-Host "Chromium $Versao para $Alvo em $PastaCheia"

$Depot = Join-Path $PastaCheia "depot_tools"
if (-not (Test-Path $Depot)) { Rodar git clone $EnderecoDepotTools $Depot }
Rodar git -C $Depot fetch origin
$DepotAlvo = if ($DepotFixo) { $DepotFixo } else { "origin/main" }
Rodar git -C $Depot checkout --detach $DepotAlvo
$DepotUsado = (git -C $Depot rev-parse HEAD).Trim()
$env:DEPOT_TOOLS_UPDATE = "0"
$env:DEPOT_TOOLS_WIN_TOOLCHAIN = "0"
$env:PATH = "$Depot;$env:PATH"
$Inicio = Join-Path $Depot "bootstrap\win_tools.bat"
if (Test-Path $Inicio) { Rodar cmd /c $Inicio }

$Src = Join-Path $PastaCheia "src"
Push-Location $PastaCheia
try {
    if (-not (Test-Path (Join-Path $PastaCheia ".gclient"))) {
        Rodar gclient config --name src --unmanaged $EnderecoChromium
    }
    if (-not (Test-Path $Src)) { Rodar git clone --depth 1 --branch $Versao $EnderecoChromium $Src }
    git -C $Src rev-parse --verify --quiet "refs/tags/$Versao" | Out-Null
    if ($LASTEXITCODE -ne 0) { Rodar git -C $Src fetch --depth 1 origin tag $Versao }
    $Cabeca = (git -C $Src rev-parse HEAD).Trim()
    $DaVersao = (git -C $Src rev-parse "refs/tags/$Versao^{commit}").Trim()
    if ($Cabeca -ne $DaVersao) {
        throw "Parei: $Src não está na versão $Versao da receita. A receita não troca a versão do navegador; use uma pasta nova com -Pasta."
    }
    Rodar gclient sync -D --no-history
} finally { Pop-Location }

Receita aplicar $Src
$Saida = Join-Path $Src "out\Manager"
Receita args $Alvo $Saida
Push-Location $Src
try {
    Rodar gn gen out\Manager
    Rodar autoninja -C out\Manager mini_installer
} finally { Pop-Location }

$Pacote = Join-Path $PastaCheia "pacote\chromium-$Versao-$Alvo"
if (Test-Path $Pacote) { Remove-Item -Recurse -Force $Pacote }
New-Item -ItemType Directory -Force $Pacote | Out-Null
$SeteZip = Join-Path $Src "third_party\lzma_sdk\bin\win64\7za.exe"
if (-not (Test-Path $SeteZip)) { $SeteZip = (Get-Command 7z -ErrorAction SilentlyContinue).Source }
if (-not $SeteZip) { throw "Parei: não achei o 7za.exe do Chromium nem o 7z no PATH para abrir o chrome.7z." }
Rodar $SeteZip x (Join-Path $Saida "chrome.7z") "-o$Pacote" -y

Push-Location $Repo
try { & $Python -m scripts.chromium.receita conferir $Alvo $Pacote } finally { Pop-Location }
$Conferencia = $LASTEXITCODE
if ($Conferencia -eq 1) { throw "Parei: o pacote em $Pacote não bate com o sha256 da receita." }

Write-Host ""
Write-Host "Pacote: $Pacote"
Write-Host "depot_tools usado: $DepotUsado"
if (-not $DepotFixo) { Write-Host "Fixe esse commit em scripts/chromium/receita.json (depot_tools) para o próximo build repetir este." }
Write-Host "Para o Manager usar este navegador: CLOAKBROWSER_BINARY_PATH = $Pacote\Chrome-bin\chrome.exe"
