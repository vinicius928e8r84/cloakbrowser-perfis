# Setup rápido (para o sócio)

Clone, uma chave e pronto. Caminho oficial do CloakBrowser — sem override de
binário, sem configuração especial.

## Pré-requisitos

- Windows 10/11 ou macOS
- Python 3.10+ e Node.js 24.15+
- ~2 GB de disco (app + binário do navegador)
- Internet no primeiro uso (baixa o binário oficial do navegador)

## 1. Clone e rode

```powershell
git clone https://github.com/vinicius928e8r84/cloakbrowser-perfis.git
cd cloakbrowser-perfis
.\run-windows.bat
```

No macOS: `./run-macos.sh`.

O script cria o `.venv`, instala as dependências e builda o frontend sozinho.

## 2. Chave

Na primeira execução o app pede a chave:

- **Pegar chave free:** clique em "get a free key" (abre
  <https://cloakbrowser.dev/free>), confirme o e-mail e volte — a chave chega
  por e-mail. Free = **1 perfil por vez**, o que basta para medir.
- **Ou já tem chave:** cole no campo.

Pelo terminal, o mesmo:

```powershell
python -m cloakbrowser login
```

A chave fica salva em `~/.cloakbrowser/license.key` (só o dono lê) e todo
launch seguinte usa ela. Não precisa pedir de novo.

## 3. Primeiro launch

Abre <http://127.0.0.1:8080>. No primeiro perfil, o app baixa o binário Pro
Stable oficial (Chromium `158.0.8127.36.1`, ~300 MB) — uma vez só.

## Se algo der errado

```powershell
python -m cloakbrowser info
```

Mostra o binário que vai abrir, o tier da licença e o estado do ambiente.

- **Sem terminal / CI / Docker:** defina `CLOAKBROWSER_LICENSE_KEY` com a chave.
- **Erro 76 (session limit):** feche um perfil antes de abrir outro — o free
  roda 1 por vez. Sessão que crashou libera o lugar sozinha em até 4 min.
- **Erro 77 (key invalid):** confira a chave ou rode `python -m cloakbrowser login`.
- **Erro 78 (license server unreachable):** sem internet: a validação cai no
  cache local por 24h; se nunca validou, conecte e abra de novo.

## Perfis

Os perfis ficam na máquina, em `AppData\Local\CloakBrowser Manager\` (Windows)
ou `~/Library/Application Support/CloakBrowser Manager/` (macOS). Cada máquina
tem os seus — compartilhar a mesma pasta entre máquinas ainda não é automático;
para usar o mesmo perfil nos dois, copie a pasta do perfil e o `profiles.db`.
