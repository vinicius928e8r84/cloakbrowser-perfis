# Porteiro do App: instalação (chief e dono)

Para quem instala. O sócio lê só o [guia do sócio](guia-do-socio-pr.md).

## O que é

Hoje os checks `Freios` e `Registro da PR` vêm de workflows do GitHub Actions (app 15368). Um workflow de outra branch pode publicar um check com o mesmo nome e sair verde sem rodar nada. Este serviço fecha esse furo: um **GitHub App nosso** publica os dois checks, e quem os roda é um serviço na VPS que executa **só o código da `main`**. O código da PR é lido como dado: nunca é importado nem executado, só conferido pelos freios da `main`.

O ruleset 29317015 passa a exigir os checks do App nosso (e não mais os do Actions). Quem não é o App não consegue publicar um check que o ruleset aceite.

## Como o serviço trabalha

- A cada 45 s lista as PRs abertas contra a `main` de quem pode escrever no repositório (`OWNER`, `MEMBER`, `COLLABORATOR`) e dos autores de bot que o `limites.json` da `main` lista. PR de estranho não gera nada e o código dela nem é baixado.
- Atualiza o espelho da `main` (`~/porteiro-app/porta`). Se o próprio código do serviço mudou na `main`, o serviço sai e o systemd o sobe de novo já na versão nova.
- Para cada PR, no head exato: busca `refs/pull/N/head`, confere o SHA, clona numa pasta limpa, tira os links simbólicos, roda `scripts/freios/freios.py --tudo --sem-testes` e o `sem_pulo` **da `main`** (como o `freios.yml`) e o `registro_da_pr.py` da `main`.
- Publica `Freios` e `Registro da PR` como check run do App, no head conferido. Falha sempre vira `failure` (nunca `neutral` nem `skipped`). Erro do próprio serviço (rede, git) também vira `failure`, marcado para tentar de novo em 5 minutos.
- Commit novo na PR, comentário novo e a passagem de 10 minutos refazem o que for preciso. Se o head mudou durante a leitura, nada é publicado para o head velho.
- Os tokens do App saem com o mínimo por uso: `contents: read` para o git, `pull_requests: read` para o registro, `checks: write` só para publicar.

Os testes dos freios (`--sem-testes`) não rodam aqui: continuam no job `testes` do CI, que não é check obrigatório do ruleset (igual hoje).

## Passos

Os passos 1 a 3 são do dono (conta do GitHub). Os demais, do chief na VPS. **Não troque o ruleset antes do passo 8.**

1. **Criar o App** (GitHub → Settings → Developer settings → GitHub Apps → New GitHub App), na conta do dono:
   - Nome: `Porteiro cloakbrowser-perfis`; Homepage: a URL do repositório.
   - Webhook: **desmarcar** *Active*. Nenhum evento.
   - Permissões do repositório (as mesmas de `scripts/freios/app_porta/manifesto.json`): `Checks: Read and write`, `Contents: Read-only`, `Pull requests: Read-only`, `Metadata: Read-only` (vem sozinha). Nenhuma outra.
   - *Where can this GitHub App be installed?*: **Only on this account**.
2. Na página do App, anotar o **App ID** e em *Private keys* clicar em *Generate a private key* (baixa um `.pem`).
3. **Instalar o App** (Install App → a conta do dono → *Only select repositories* → `cloakbrowser-perfis`). Nada de *All repositories*.
4. **Guardar a chave na VPS**, fora de qualquer repositório, só do usuário:
   ```bash
   mkdir -p ~/reservas-privadas/porteiro-app && chmod 700 ~/reservas-privadas/porteiro-app
   mv /caminho/do/arquivo-baixado.pem ~/reservas-privadas/porteiro-app/chave.pem
   chmod 600 ~/reservas-privadas/porteiro-app/chave.pem
   ```
   Apague a cópia baixada do PC. O serviço recusa chave com permissão aberta, dentro de repositório git ou dentro da pasta de trabalho. A chave nunca entra no repositório (o freio `segredo` barra `*.pem`).
5. **Escrever a configuração** `~/reservas-privadas/porteiro-app/config.json` (troque `APP_ID`; `chmod 600`):
   ```json
   {
     "app_id": "APP_ID",
     "repositorio": "vinicius928e8r84/cloakbrowser-perfis",
     "chave": "~/reservas-privadas/porteiro-app/chave.pem",
     "trabalho": "~/porteiro-app"
   }
   ```
6. **Clonar a `main`** (o repositório é público, não precisa de token) e **instalar o serviço** (depois que esta PR for mesclada):
   ```bash
   git clone --branch main https://github.com/vinicius928e8r84/cloakbrowser-perfis.git ~/porteiro-app/porta
   mkdir -p ~/.config/systemd/user
   cp ~/porteiro-app/porta/scripts/freios/app_porta/porteiro-app.service ~/.config/systemd/user/
   systemctl --user daemon-reload
   ```
   Antes de ligar, confira tudo o que o GitHub diz do App, sem publicar nada:
   ```bash
   cd ~/porteiro-app/porta && PORTEIRO_APP_CONFIG=~/reservas-privadas/porteiro-app/config.json python3 -m scripts.freios.app_porta conferir
   ```
   Tem de terminar com `tudo certo`. Cada linha `✗` diz o que ajustar (permissão a mais, evento assinado, instalação em todos os repositórios, chave de outro App).
7. **Ligar e ver os checks do App aparecerem:**
   ```bash
   systemctl --user enable --now porteiro-app.service
   journalctl --user -u porteiro-app.service -f
   ```
   Abra (ou use) uma PR de teste: em até ~1 minuto aparecem, na aba *Checks*, `Freios` e `Registro da PR` com o nome do App. Confira no head da PR com a API: `gh api repos/vinicius928e8r84/cloakbrowser-perfis/commits/<SHA>/check-runs --jq '.check_runs[] | [.name,.app.id,.conclusion]'` (o `app.id` do nosso é o App ID do passo 2).
8. **Só agora, trocar o ruleset** (dono ou chief com permissão de admin): no ruleset 29317015 (*Porta da main*), nos dois checks obrigatórios (`Freios` e `Registro da PR`), trocar o `integration_id` de `15368` pelo **App ID** do passo 2. Pela interface: Settings → Rules → Rulesets → *Porta da main* → *Require status checks to pass* → em cada check, escolher o App nosso em *Add checks* (fonte do check). Salvar.
9. **Provar:** abra uma PR descartável de uma branch qualquer que **só** contenha um workflow publicando um check `Freios` verde pela API. O botão de mesclar tem de continuar bloqueado, esperando o `Freios` do App. Feche a PR.

## Voltar atrás

Se algo der errado: no ruleset, volte o `integration_id` dos dois checks para `15368` (o `freios.yml` e o `registro-da-pr.yml` continuam publicando como hoje). Depois `systemctl --user disable --now porteiro-app.service`. Revogar o acesso: apague a chave na página do App (*Private keys*) e a pasta `~/reservas-privadas/porteiro-app`.

## Dia a dia

- Estado e erros: `journalctl --user -u porteiro-app.service -n 100`; `systemctl --user status porteiro-app.service`.
- Um ciclo só, para ver o que ele faria: `cd ~/porteiro-app/porta && PORTEIRO_APP_CONFIG=... python3 -m scripts.freios.app_porta uma-vez`.
- Se o serviço ficar parado, as PRs ficam sem os checks e **não mesclam** (falha para o lado seguro).
- O serviço se atualiza sozinho quando a `main` muda. Mudança em `scripts/freios/app_porta/` é de atenção ALTA e tem o dono como responsável no CODEOWNERS.
- Trocar a chave: gere outra na página do App, troque o arquivo, `systemctl --user restart porteiro-app.service`, apague a antiga.

## O que este serviço não cobre

- Quem tem o usuário `factory` na VPS lê a chave. O limite é o acesso à VPS.
- Quem é admin do repositório pode mudar o ruleset (já é assim hoje).
- O CI de verdade (testes do código) continua nos workflows; aqui só os dois checks da porta.
