# Engine build (motor local deste PC)

> **Superseded:** the project moved to the official Pro Stable binary
> (`158.0.8127.36.1`) with a purchased Solo license. This local engine stays
> only as a historical record of the earlier setup.

Retificação da receita original: o binário em uso **não** é um Chromium puro da
tag `146.0.7680.177`. Ele carrega as chaves de impressão digital da CloakHQ
(`fingerprint-gpu-vendor`, `fingerprint-webrtc-ip`, `fingerprint-timezone`,
`fingerprint-screen-width`, `fingerprint-hardware-concurrency` etc.), ou seja: é
o **motor do CloakBrowser Pro 146.0.7680.177**, com o componente de validação
de licença removido localmente, para uso interno neste PC. A assinatura de
vendor ausente e as datas de 20/05 em `chrome.exe`/`chrome.dll` vêm dessa
reconstrução local.

## Identidade do artefato

`SHA256SUMS` é a identidade canônica do binário em uso:

- `chrome.exe` = `03f53661a5c47e7b0a661bee2bce8a0d302b7a60834c328df417561fa0636d80`
- `chrome.dll` = `ed7009a70d76fa4da222a5b37c34012d77fcc04092ef8df5fb572062940fa4dd`

## Escopo

Este motor é **local e interno** (não redistribuído). Os workers do projeto
seguem o caminho oficial: binário Pro baixado pelo wrapper com chave oficial
(free, 1 perfil por vez — suficiente para medição). A pasta `args.gn` /
`build.ps1` descreve um rebuild de referência do Chromium da tag e fica aqui
como contexto; não descreve o binário em uso.

## Runtime (por máquina, fora do repo)

- `CLOAKBROWSER_BINARY_PATH` — caminho do `chrome.exe` do motor local
  (variável de usuário; só afeta este PC).
- `CLOAKBROWSER_LICENSE_KEY` — valor de instalação local para exibição de
  status do Manager.

Não imprima esses valores em logs de workers (campos com paths de usuário).
