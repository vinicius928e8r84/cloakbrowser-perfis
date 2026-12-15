# Porteiro do App: instalação (chief e dono)

Para quem instala. O sócio lê só o [guia do sócio](guia-do-socio-pr.md).

## O que é

Hoje os checks `Freios` e `Registro da PR` vêm de workflows do GitHub Actions (app 15368). Um workflow de outra branch pode publicar um check com o mesmo nome e sair verde sem rodar nada. Este serviço fecha esse furo: um **GitHub App nosso** publica os dois checks, e quem os roda é um serviço na VPS que executa **só o código da `main`**. O código da PR é lido como dado: nunca é importado nem executado, só conferido pelos freios da `main`.

O ruleset 29317015 passa a exigir os checks do App nosso (e não mais os do Actions). Quem não é o App não consegue publicar um check que o ruleset aceite.

## Como o serviço trabalha

- A cada 45 s lista as PRs abertas contra a `main` de quem pode escrever no repositório (`OWNER`, `MEMBER`, `COLLABORATOR`) e dos autores de bot que o `limites.json` da `main` lista. PR de estranho não gera nada e o código dela nem é baixado.
- Atualiza o espelho da `main` (`/var/lib/porteiro-app/porta`). Se o próprio código do serviço mudou na `main`, o serviço sai e o systemd o sobe de novo já na versão nova.
- Para cada PR, no head exato: busca `refs/pull/N/head`, confere o SHA, clona numa pasta limpa, tira os links simbólicos, roda `scripts/freios/freios.py --tudo --sem-testes` e o `sem_pulo` **da `main`** (como o `freios.yml`) e o `registro_da_pr.py` da `main`.
- Publica `Freios` e `Registro da PR` como check run do App, no head conferido. Falha sempre vira `failure` (nunca `neutral` nem `skipped`). Erro do próprio serviço (rede, git) também vira `failure`, marcado para tentar de novo: os freios esperam 5 minutos; o registro tenta de novo no ciclo seguinte (45 s).
- Commit novo na PR, comentário novo e a passagem de 10 minutos refazem o que for preciso. Se o head mudou durante a leitura, nada é publicado para o head velho.
- Nunca fica um verde velho para trás: antes de reavaliar o `Registro da PR` (ou de rodar os `Freios`), o serviço cria um check novo "em andamento" para o mesmo head, porque o GitHub ignora a volta de um check concluído para "em andamento"; o check novo é o que vale, e o concluído antigo fica no histórico do commit; se a leitura da PR der erro, ele vira `failure` até a próxima tentativa que funcione. Quando os freios de uma PR demoram, os registros de todas as PRs são reavaliados entre um freio e o seguinte. Um erro da API do GitHub numa PR atrasa só aquela PR, não as outras.
- Duas PRs abertas com o mesmo head reprovam o `Registro da PR` das duas ("o mesmo head está em mais de uma PR aberta"): os checks valem por commit e não dizem de qual PR são, e a autoria dos freios depende do ramo e do autor. Feche a repetida e o registro volta a ser conferido. Os freios desse head rodam uma vez só.
- Os tokens do App saem com o mínimo por uso: `contents: read` para o git, `pull_requests: read` para o registro, `checks: write` só para publicar.

Os testes dos freios (`--sem-testes`) não rodam aqui: continuam no job `testes` do CI, que não é check obrigatório do ruleset (igual hoje).

## Onde o serviço roda e por quê

O serviço é uma **unit do sistema** (`/etc/systemd/system/porteiro-app.service`) que roda como um usuário próprio, `porteiro-app`, sem shell e sem acesso ao home de ninguém. Isso é de propósito: como unit de *usuário* (`systemctl --user`), o systemd 255 desta VPS não cria o namespace de montagem, e `ProtectSystem`, `ProtectHome`, `ReadWritePaths` e `PrivateTmp` viram texto sem efeito (medido: `touch ~/x` dava certo dentro de `systemd-run --user -p ProtectHome=read-only`). E, mesmo valendo, o serviço leria o home inteiro do dono, onde ficam credenciais como a sessão do `gh`.

| O quê | Onde | Dono e modo |
|---|---|---|
| Chave do App e configuração | `/etc/porteiro-app/` | `porteiro-app`, `0700`; arquivos `0600` |
| Espelho da `main`, clones, venv, `node_modules` | `/var/lib/porteiro-app/` | `porteiro-app`, `0700` |
| Credenciais do dono (`gh`, SSH, etc.) | `/home/factory` | invisível ao serviço (`ProtectHome=yes`) |

Só `/var/lib/porteiro-app` é gravável para o serviço; o resto do disco é somente leitura (inclusive `/etc/porteiro-app`, que o serviço lê mas não reescreve, e o `/run` do host, onde ficam `/run/lock`, `/run/screen` e `/run/cloud-init/tmp`, pastas `1777` em que qualquer usuário escreveria: `ReadOnlyPaths=`; os sockets de `/run`, como o do DNS, continuam acessíveis para conectar), `/tmp`, `/dev/shm` e a fila de mensagens `/dev/mqueue` são só dele (o `/dev/shm` e o `/dev/mqueue` do host não aparecem: `PrivateIPC=yes`) e o `/proc` só mostra os processos dele. Tudo o que ele cria nasce `0600` (`UMask=0077`). Não tem capacidade nenhuma, não ganha privilégio, não cria namespace, não troca de usuário e só faz as chamadas de sistema de um serviço comum (`SystemCallFilter=@system-service`, sem `@privileged` e `@resources`). `MemoryDenyWriteExecute` fica de fora de propósito: o node do ESLint precisa de memória executável.

## Passos

Os passos 1 a 3 são do dono (conta do GitHub). Os demais, do chief na VPS (precisam de `sudo`). **Não troque o ruleset antes do passo 9.**

1. **Criar o App** (GitHub → Settings → Developer settings → GitHub Apps → New GitHub App), na conta do dono:
   - Nome: `Porteiro cloakbrowser-perfis`; Homepage: a URL do repositório.
   - Webhook: **desmarcar** *Active*. Nenhum evento.
   - Permissões do repositório (as mesmas de `scripts/freios/app_porta/manifesto.json`): `Checks: Read and write`, `Contents: Read-only`, `Pull requests: Read-only`, `Metadata: Read-only` (vem sozinha). Nenhuma outra.
   - *Where can this GitHub App be installed?*: **Only on this account**.
2. Na página do App, anotar o **App ID** e em *Private keys* clicar em *Generate a private key* (baixa um `.pem`).
3. **Instalar o App** (Install App → a conta do dono → *Only select repositories* → `cloakbrowser-perfis`). Nada de *All repositories*.
4. **Criar o usuário do serviço e as pastas**, na VPS:
   ```bash
   sudo useradd --system --user-group --home-dir /var/lib/porteiro-app --shell /usr/sbin/nologin porteiro-app
   sudo install -d -o porteiro-app -g porteiro-app -m 700 /etc/porteiro-app /var/lib/porteiro-app
   ```
5. **Guardar a chave e a configuração** (troque `APP_ID`), só do usuário do serviço e fora de qualquer repositório:
   ```bash
   sudo install -o porteiro-app -g porteiro-app -m 600 /caminho/do/arquivo-baixado.pem /etc/porteiro-app/chave.pem
   shred -u /caminho/do/arquivo-baixado.pem
   sudo -u porteiro-app tee /etc/porteiro-app/config.json >/dev/null <<'EOF'
   {
     "app_id": "APP_ID",
     "repositorio": "vinicius928e8r84/cloakbrowser-perfis",
     "chave": "/etc/porteiro-app/chave.pem",
     "trabalho": "/var/lib/porteiro-app"
   }
   EOF
   sudo chmod 600 /etc/porteiro-app/config.json
   sudo -u factory cat /etc/porteiro-app/chave.pem   # tem de dar "Permission denied"
   ```
   Apague também a cópia baixada do PC. O serviço recusa chave com permissão aberta, dentro de repositório git ou dentro da pasta de trabalho. A chave nunca entra no repositório (o freio `segredo` barra `*.pem`).
6. **Clonar a `main`** (o repositório é público, não precisa de token) e **instalar a unit** (depois que esta PR for mesclada):
   ```bash
   sudo -u porteiro-app git clone --branch main https://github.com/vinicius928e8r84/cloakbrowser-perfis.git /var/lib/porteiro-app/porta
   sudo install -m 644 /var/lib/porteiro-app/porta/scripts/freios/app_porta/porteiro-app.service /etc/systemd/system/porteiro-app.service
   sudo systemctl daemon-reload
   ```
   Antes de ligar, confira tudo o que o GitHub diz do App, sem publicar nada:
   ```bash
   sudo -u porteiro-app bash -c 'cd /var/lib/porteiro-app/porta && PORTEIRO_APP_CONFIG=/etc/porteiro-app/config.json python3 -m scripts.freios.app_porta conferir'
   ```
   Tem de terminar com `tudo certo`. Cada linha `✗` diz o que ajustar (permissão a mais, evento assinado, instalação em todos os repositórios, chave de outro App).
7. **Provar o isolamento** (a unit instalada, não só o texto dela). Ela tem de dar nota baixa e o sandbox tem de negar de verdade o que o texto promete:
   ```bash
   sudo systemd-analyze security porteiro-app.service --no-pager | tail -1
   ```
   Esperado nesta VPS (systemd 255): `Overall exposure level for porteiro-app.service: 1.1 OK` (a unit antiga, de usuário, dava 8.0 EXPOSED). Agora o efeito, com as mesmas propriedades da unit:
   ```bash
   props=(); while IFS= read -r linha; do props+=(--property="$linha"); done < <(sed -n '/^\[Service\]/,/^\[Install\]/p' /etc/systemd/system/porteiro-app.service | grep -E '^(User|Group|StateDirectory|ConfigurationDirectory|UMask|NoNewPrivileges|CapabilityBoundingSet|AmbientCapabilities|Protect|Private|ReadOnlyPaths|TemporaryFileSystem|ProcSubset|Restrict|LockPersonality|RemoveIPC|KeyringMode|SystemCall)')
   sudo systemd-run --wait --pipe --collect "${props[@]}" bash -c 'for c in "ls /home/factory" "touch /usr/prova" "touch /etc/prova" "touch /etc/porteiro-app/config.json" "touch /dev/shm/prova" "touch /run/lock/prova" "touch /run/screen/prova" "touch /run/cloud-init/tmp/prova" "touch /var/lib/porteiro-app/prova"; do if bash -c "$c" >/dev/null 2>&1; then echo "PODE   $c"; else echo "NEGADO $c"; fi; done; grep NoNewPrivs /proc/self/status; id -un; echo fila_do_servico=$(stat -c %D /dev/mqueue)'
   sudo rm -f /var/lib/porteiro-app/prova
   echo fila_do_host=$(stat -c %D /dev/mqueue)
   ```
   Esperado: `NEGADO` nas oito primeiras linhas (as três de `/run` também dão `NEGADO` quando a pasta não existe nesta máquina: aí a prova não diz nada sobre ela, confira que as que existem aparecem em `ls -d /run/lock /run/screen /run/cloud-init/tmp`), `PODE` só em `touch /var/lib/porteiro-app/prova`, `NoNewPrivs: 1` e `porteiro-app`. A última linha da sonda e o `echo` depois dela têm de mostrar números **diferentes** em `fila_do_servico=` e `fila_do_host=`: é o identificador da fila de mensagens `/dev/mqueue`, e igual quer dizer que o `PrivateIPC=yes` não valeu e o serviço escreve na fila do host (não dá para provar com um arquivo, porque o `RemoveIPC=yes` apaga o que o serviço criou ao parar). Se `ls /home/factory` der `PODE`, não ligue o serviço.
8. **Ligar e ver os checks do App aparecerem:**
   ```bash
   sudo systemctl enable --now porteiro-app.service
   sudo journalctl -u porteiro-app.service -f
   ```
   Abra (ou use) uma PR de teste: em até ~1 minuto aparecem, na aba *Checks*, `Freios` e `Registro da PR` com o nome do App. Confira no head da PR com a API: `gh api repos/vinicius928e8r84/cloakbrowser-perfis/commits/<SHA>/check-runs --jq '.check_runs[] | [.name,.app.id,.conclusion]'` (o `app.id` do nosso é o App ID do passo 2).
9. **Só agora, trocar o ruleset** (dono ou chief com permissão de admin): no ruleset 29317015 (*Porta da main*), nos dois checks obrigatórios (`Freios` e `Registro da PR`), trocar o `integration_id` de `15368` pelo **App ID** do passo 2. Pela interface: Settings → Rules → Rulesets → *Porta da main* → *Require status checks to pass* → em cada check, escolher o App nosso em *Add checks* (fonte do check). Salvar.
10. **Provar:** abra uma PR descartável de uma branch qualquer que **só** contenha um workflow publicando um check `Freios` verde pela API. O botão de mesclar tem de continuar bloqueado, esperando o `Freios` do App. Feche a PR.

## Voltar atrás

Se algo der errado: no ruleset, volte o `integration_id` dos dois checks para `15368` (o `freios.yml` e o `registro-da-pr.yml` continuam publicando como hoje). Depois:

```bash
sudo systemctl disable --now porteiro-app.service
sudo rm /etc/systemd/system/porteiro-app.service && sudo systemctl daemon-reload
```

Revogar o acesso: apague a chave na página do App (*Private keys*) e depois `sudo shred -u /etc/porteiro-app/chave.pem && sudo rm -rf /etc/porteiro-app /var/lib/porteiro-app && sudo userdel porteiro-app`.

## Dia a dia

- Estado e erros: `sudo journalctl -u porteiro-app.service -n 100`; `systemctl status porteiro-app.service`.
- Um ciclo só, para ver o que ele faria (com o serviço parado, porque a pasta de trabalho tem trava): `sudo -u porteiro-app bash -c 'cd /var/lib/porteiro-app/porta && PORTEIRO_APP_CONFIG=/etc/porteiro-app/config.json python3 -m scripts.freios.app_porta uma-vez'`.
- Se o serviço ficar parado, a PR com commit novo fica sem os checks do head novo e **não mescla** (falha para o lado seguro). Mas o que já está verde num head continua verde até o serviço voltar: uma revisão FINDINGS ou um comentário que derrubaria o `Registro da PR` só vale depois que ele volta. Antes de mesclar, confira `systemctl is-active porteiro-app.service` e suba de novo se precisar.
- O código do serviço se atualiza sozinho quando a `main` muda (o serviço sai e o systemd o sobe de novo). A **unit** não: quando `porteiro-app.service` mudar na `main`, repita o `install` do passo 6, `sudo systemctl daemon-reload`, `sudo systemctl restart porteiro-app.service` e a prova do passo 7. Mudança em `scripts/freios/app_porta/` é de atenção ALTA e tem o dono como responsável no CODEOWNERS.
- Trocar a chave: gere outra na página do App, `sudo install -o porteiro-app -g porteiro-app -m 600 nova.pem /etc/porteiro-app/chave.pem`, `sudo systemctl restart porteiro-app.service`, apague a antiga na página do App.

## O que este serviço não cobre

- Quem é root na VPS (quem tem `sudo`) lê a chave. O limite é o acesso de administrador à VPS. O usuário `factory` e os outros usuários comuns não leem a chave, e o serviço não enxerga as credenciais do dono.
- O código da `main` e as ferramentas que ele chama (git, ruff, ESLint) rodam com o mesmo usuário do serviço, e esse usuário lê a chave. Por isso o código da PR nunca é executado, só lido como dado.
- Quem é admin do repositório pode mudar o ruleset (já é assim hoje).
- O CI de verdade (testes do código) continua nos workflows; aqui só os dois checks da porta.
