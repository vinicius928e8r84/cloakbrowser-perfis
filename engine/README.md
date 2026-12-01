# Engine build (receita do Chromium próprio)

Receita canônica do binário do navegador usado por este projeto. Qualquer
máquina pode reproduzir o build a partir daqui — o checkout do Chromium fica
em infra de build; o que o repo guarda é a receita completa.

## Versão

- Chromium **146.0.7680.177**, Windows x64 (`target_cpu = "x64"`)
- Fonte: tag `146.0.7680.177` de
  <https://chromium.googlesource.com/chromium/src.git>

## Patches

**Nenhum.** O build é um Chromium puro da tag acima. Ele não inclui o gate de
licença do binário Pro da CloakHQ (código fechado deles) — a ausência do gate
vem do build em si, não de modificações. Funções novas nossas, quando surgirem,
entram como um arquivo por patch em `patches/`.

## args.gn

Ver [`args.gn`](args.gn). Notas:

- `is_official_build = true`, `symbol_level = 0`: build de release, sem símbolos.
- `chrome_pgo_phase = 0`: PGO desligado para o build ser reproduzível sem
  depender do perfil PGO da Google.
- `proprietary_codecs = true` + `ffmpeg_branding = "Chrome"`: codecs padrão de
  navegador (H.264/AAC).

## Build

Ver [`build.ps1`](build.ps1). Resumo:

```powershell
fetch --nohooks chromium
gclient sync -D -r 146.0.7680.177
gn gen out/Release
autoninja -C out/Release chrome chromedriver
```

Pré-requisitos: `depot_tools`, Visual Studio 2022 com SDK do Windows 10/11.

## Conferência de integridade

Ver [`SHA256SUMS`](SHA256SUMS). Compare o `chrome.exe` e o `chrome.dll` do seu
build (ou do binário em uso) contra esses hashes. Build da Google não é
byte-a-byte determinístico entre máquinas; hashes batem para o artefato
produzido por esta receita na máquina de build original. Um build recompilado
pode divergir nos bytes sem divergir na semântica — nesses casos, compare a
versão (`FileVersion`/`ProductVersion` = `146.0.7680.177`) e a ausência de
strings de licença (`CLOAKBROWSER`, `cb_`) no binário.

## Runtime (por máquina, fora do repo)

O binário é apontado por variáveis de usuário padrão do wrapper
`cloakbrowser` (mecanismo documentado em `cloakbrowser.download`):

- `CLOAKBROWSER_BINARY_PATH` — caminho do `chrome.exe` do build local.
- `CLOAKBROWSER_LICENSE_KEY` — valor de instalação local usado pelo Manager
  apenas para exibição de status; o build local não valida chave contra
  servidor nenhum.

Não imprima esses valores em logs de workers (campos com paths de usuário).
