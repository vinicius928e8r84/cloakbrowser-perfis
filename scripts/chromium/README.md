# Receita do Chromium próprio

O Manager pode abrir os perfis com um Chromium compilado em casa, em vez do navegador que ele baixa. O código-fonte do Chromium tem dezenas de GB e não cabe num repo git; o que fica aqui é a **receita**: com ela, qualquer pessoa baixa a mesma versão, aplica os mesmos patches, compila com os mesmos argumentos e confere pelo sha256 que o binário saiu igual.

> **Estado:** os scripts ainda não foram rodados de ponta a ponta (o build leva horas e ocupa perto de 100 GB). No primeiro build, anote o que precisou mudar e corrija a receita na mesma hora. Faltam dados que só o dono tem; estão em [O que falta](#o-que-falta).

## O que está aqui

| Arquivo | O que é |
| --- | --- |
| `receita.json` | Versão do Chromium (tag), commit do depot_tools e o sha256 esperado de cada alvo. |
| `args.gn` | Argumentos do `gn`. O script acrescenta o `target_cpu` do alvo. |
| `patches/` | Os patches próprios, um arquivo por patch. Hoje: nenhum. |
| `construir_windows.ps1` | Build no Windows x64, do checkout ao pacote. |
| `construir_macos.sh` | Build no Mac (Apple Silicon ou Intel), do checkout ao pacote. |
| `receita.py` | Apoio dos dois scripts: lê a receita, escreve o `args.gn`, aplica os patches, confere e grava o sha256. |

Versão fixada: **146.0.7680.177**. A receita não troca a versão do navegador: mudar a tag em `receita.json` é decisão do dono, numa PR própria.

## Antes do primeiro build

Os dois sistemas: uns 100 GB livres, 16 GB de memória ou mais, `git` e Python 3 no PATH. A pasta do build fica **fora** do repo (o script recusa uma pasta dentro dele).

**Windows.** Visual Studio 2022 com "Desktop development with C++", "MFC/ATL" e o Windows SDK com "Debugging Tools for Windows", nas versões que o guia oficial da tag pede: [windows_build_instructions.md](https://chromium.googlesource.com/chromium/src/+/refs/tags/146.0.7680.177/docs/windows_build_instructions.md). O mesmo guia lista os ajustes do `git` (`core.autocrlf false` e outros), que valem para a conta inteira e por isso o script não faz sozinho.

**Mac.** O Xcode completo (não só as ferramentas de linha de comando), selecionado com `sudo xcode-select -s /Applications/Xcode.app`, na versão que o guia da tag pede: [mac_build_instructions.md](https://chromium.googlesource.com/chromium/src/+/refs/tags/146.0.7680.177/docs/mac_build_instructions.md).

## Como compilar

Da raiz do repo:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\chromium\construir_windows.ps1 -Pasta C:\src\chromium
```

```bash
scripts/chromium/construir_macos.sh ~/chromium
```

Sem a pasta, vale a variável `CHROMIUM_PASTA` ou o padrão (`C:\src\chromium` e `~/chromium`). Os passos, iguais nos dois:

1. Baixa o depot_tools e o deixa no commit de `receita.json` (vazio: o mais novo, e o script mostra qual foi para você fixar). A atualização automática dele fica desligada.
2. Baixa só a tag do Chromium (`git clone --depth 1`) e as dependências dela (`gclient sync -D --no-history`). Se a pasta já tem um checkout em outra versão, o script para.
3. Aplica os patches de `patches/`, em ordem. Um patch já aplicado é pulado; um que não entra faz o script parar.
4. Escreve `out/Manager/args.gn` e compila: `mini_installer` no Windows, `chrome` no Mac.
5. Monta o pacote em `<pasta>/pacote/chromium-<versão>-<alvo>/`: no Windows, o `chrome.7z` aberto (`Chrome-bin\chrome.exe` e `Chrome-bin\<versão>\chrome.dll`); no Mac, o `Chromium.app`.
6. Confere o sha256 com o da receita e mostra o caminho para `CLOAKBROWSER_BINARY_PATH`.

Rodar de novo na mesma pasta continua de onde parou.

## Conferir que o binário é o da receita

```bash
python -m scripts.chromium.receita conferir windows-x64 <pasta do pacote>
```

Confere o `chrome.exe` e o `chrome.dll` (no Mac, o executável e o `Chromium Framework`). Sai com 0 se tudo bate, 1 se algum difere e 2 se falta arquivo ou a receita ainda não tem o sha256 do alvo. O Chromium compila de forma determinística quando versão, `args.gn`, patches, depot_tools e o compilador são os mesmos; um sha256 diferente quer dizer que alguma dessas peças mudou.

Depois do primeiro build que você aprovar, grave o sha256 e faça commit do `receita.json`:

```bash
python -m scripts.chromium.receita gravar windows-x64 <pasta do pacote>
```

## Patches

Um arquivo por patch em `patches/`, no formato de `git diff` a partir do `src` (veja `patches/README.md`). Para entrar aqui, o patch precisa:

- poder ser público, porque o repo é público. Patch de terceiro com licença fechada não entra; os patches e a configuração de build da CloakHQ, por exemplo, são dela ([BINARY-LICENSE.md](../../BINARY-LICENSE.md));
- não mexer no motor de impressão digital: mudar como o navegador se apresenta aos sites está fora desta receita (issue #83);
- dizer no nome o que faz, e caber na versão fixada.

## Variáveis de ambiente do Manager

O Manager lê duas variáveis de usuário ligadas ao navegador. Nenhum valor delas entra no repo, nem caminho com nome de usuário.

| Variável | Para quê |
| --- | --- |
| `CLOAKBROWSER_BINARY_PATH` | Caminho do executável que o Manager abre no lugar do navegador baixado: `...\Chrome-bin\chrome.exe` no Windows, `.../Chromium.app/Contents/MacOS/Chromium` no Mac. Sem ela, o Manager usa o navegador que ele mesmo baixa. |
| `CLOAKBROWSER_LICENSE_KEY` | Chave de licença do CloakBrowser Pro. A receita não usa a chave. |

No Windows, defina-as em "Variáveis de ambiente" da conta (ou `setx NOME valor`) e abra o Manager de novo. No Mac, `export NOME=valor` no Terminal de onde o Manager sobe. A chave também pode ficar nas Configurações do Manager.

## O que falta

Só o dono tem estes dados; cada um entra numa PR à parte:

- o commit do depot_tools usado no build que roda hoje no PC (campo `depot_tools` de `receita.json`);
- o `args.gn` desse build, se diferente do daqui (`gn args out/<pasta> --list --short --overrides-only` mostra o que foi mudado);
- os patches desse build que podem ser públicos;
- o sha256 do `chrome.exe` e do `chrome.dll` gerados pela receita (`gravar`, acima).
