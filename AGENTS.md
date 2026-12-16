# Agent Instructions

## Frontend

Antes de criar ou alterar uma tela, consulte o [padrão aprovado do frontend](docs/padrao-frontend.md) e o Guia visual do painel. Reutilize o componente indicado para a mesma interação. Ao introduzir um padrão novo, registre o exemplo e onde ele é usado.

## Desenvolvimento no GitHub privado

As tarefas do Codex e dos demais agentes começam na versão publicada de `pessoal/agentes/alteracoes-do-mac`. O remoto `pessoal` deve apontar para `aquilesneri/multilogin`.

1. Confira o status, os remotos e as worktrees. Preserve as alterações da pasta de origem.
2. Rode `git fetch pessoal`. Crie uma worktree e uma branch por tarefa. No Codex, use `git worktree add -b agente/codex-NOME ~/.codex/worktrees/multilogin-NOME/cloakbrowser-perfis pessoal/agentes/alteracoes-do-mac` e vincule a pasta ao chat. Troque `NOME` pelo nome da tarefa.
3. Faça as edições e os testes naquela pasta. Para rodar o painel ou o app, use porta e diretório de dados próprios para a tarefa.
4. Compare a branch com a base, revise os arquivos removidos e publique apenas a branch da tarefa em `pessoal`. Use o e-mail no-reply do GitHub da conta dona do privado nos novos commits.
5. Integre em `agentes/alteracoes-do-mac` quando o usuário pedir uma versão comum. Confira os dois lados dos conflitos, valide o resultado integrado e publique no privado. Envie uma branch ou abra um PR no repositório do Vinicius somente mediante pedido explícito.

Este fluxo substitui as instruções de push e limpeza de stashes ou branches do fluxo geral abaixo no trabalho privado. Preserve arquivos e branches de outras sessões.

This project uses **bd** (beads) for issue tracking. Run `bd onboard` to get started.

## Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --status in_progress  # Claim work
bd close <id>         # Complete work
bd sync               # Sync with git
```

## Landing the Plane (Session Completion)

**When ending a work session**, you MUST complete ALL steps below. Work is NOT complete until `git push` succeeds.

**MANDATORY WORKFLOW:**

1. **File issues for remaining work** - Create issues for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **PUSH TO REMOTE** - This is MANDATORY:
   ```bash
   git pull --rebase
   bd sync
   git push
   git status  # MUST show "up to date with origin"
   ```
5. **Clean up** - Clear stashes, prune remote branches
6. **Verify** - All changes committed AND pushed
7. **Hand off** - Provide context for next session

**CRITICAL RULES:**
- Work is NOT complete until `git push` succeeds
- NEVER stop before pushing - that leaves work stranded locally
- NEVER say "ready to push when you are" - YOU must push
- If push fails, resolve and retry until it succeeds


## Freios

`python scripts/freios/freios.py --commit` confere tamanho e comentários do que está no commit; `--tudo` confere o índice inteiro e os commits da branch (tamanho, comentários e docstrings, sintaxe de JSON, segredos, dados pessoais, `print()` e `console.log` esquecidos, binários, ruff, ESLint e autoria). Cada verificação diz o conserto quando falha. Vale para Python, TS/TSX, JS, CSS, shell, PowerShell, YAML e TOML.

O teto de tamanho, de comentários, de dados pessoais e de `print()`/`console.log` de cada arquivo é a medida dele na `main`, no ponto em que a branch saiu dela: encolher passa, crescer reprova e arquivo novo nasce dentro dos limites (20000 bytes, 1000 linhas). Os tetos ficam em `scripts/freios/limites.json` e as exceções, com motivo, num só arquivo, `scripts/freios/excecoes.json` (que o ruff e o ESLint também leem); mudar um deles é decisão do dono. O ESLint pede `npm ci --prefix scripts/freios` uma vez; sem isso o freio avisa e pula. Os nomes que o freio de dados pessoais barra ficam numa lista fora do repo: o arquivo de `FREIOS_NOMES` ou `~/.config/freios/nomes.txt`, um nome por linha; sem a lista, o freio avisa e só confere e-mail, IP e caminho de usuário. Ligue os ganchos uma vez por clone com `git config core.hooksPath .githooks`. Testes dos freios: `python -m unittest discover -s scripts/freios -t .`.

Os freios leem a própria configuração (`limites.json`, `excecoes.json`, `ruff.toml`, `eslint.config.mjs`, o ESLint instalado) da pasta de onde eles rodam, e não do repositório conferido: rodando `python -I <outra cópia>/scripts/freios/freios.py --tudo` de dentro de um checkout, nada desse checkout é importado nem serve de regra, e o ruff não respeita o `.gitignore` nem o `.ignore` do checkout (`respect-gitignore = false`). As pastas que só existem na máquina de quem trabalha (`.venv-build`, `build_native`, `dist_native`, `debug`, `.plans`, `.claude` e as demais de `pastas_locais`, na entrada do ruff do `limites.json`) ficam fora do ruff enquanto o git não rastreia nada dentro delas; com um arquivo rastreado, a pasta inteira é conferida. `.github/CODEOWNERS` lista o que as portas da `main` executam ou leem (`.github/`, `.githooks/`, `.agents/`, `.claude/`, `AGENTS.md`, `CLAUDE.md`, `scripts/freios/`, `scripts/porteiro/`), a configuração dos testes (`pyproject.toml`, `conftest.py`, `frontend/package.json` e o lock, a configuração do vitest e do vite), `packaging/`, `backend/requirements.txt` e os arquivos da impressão digital (`backend/browser_manager.py`, `backend/perfil_padrao.py`, `backend/profile_os.py`, `backend/aquecimento_*.py`): tudo com o dono como único responsável.

No GitHub, quem decide é o código da `main`, nunca o da PR. O workflow "Freios" baixa a `main` em `porta/` e a PR em `pr/`, e roda `python -I ../porta/scripts/freios/freios.py --tudo` sobre os arquivos da PR; os testes dos freios da `main` rodam em `porta/`. Só depois os freios da própria PR rodam sobre ela, para uma PR que muda os freios provar que passa neles. O "Registro da PR" roda com a `main` sozinha no disco. Os dois reprovam uma PR que aponta para outro ramo que não a `main`. Consequência: uma mudança nos workflows que precise de código novo dos freios entra em duas PRs, primeiro o código e depois o workflow, porque o workflow da PR roda com os freios que já estão na `main`.

## Qualidade dos testes

`python -m scripts.porteiro.qualidade backend` (ou `tela`) mede os testes de uma PR contra a `main`: quanto das linhas novas de código de produto algum teste executa, quantos mutantes dessas linhas os testes matam (cosmic-ray no backend, StrykerJS na tela; acima do teto, um sorteio que usa o head como semente) e se algum teste que já estava na `main` sumiu, foi pulado ou enfraqueceu. Teste alterado é comparado com a versão dele na `main`: a versão da `main` roda contra o código da PR, e os mutantes que ela matava no código que a PR não mexeu têm de continuar morrendo com a versão nova; e um caso que já existia não pode ficar com menos conferências (`assert`, `expect`, `raises`) do que tinha. O que depende de aprovação sai na lista "Precisa da aprovação do dono neste head". Acrescentar teste é livre. Os pisos e os tetos ficam em `qualidade`, no `scripts/freios/limites.json`; enquanto `modo` for `informativo`, ficar abaixo do piso só avisa. Quando não consegue medir, o comando sai com código 2 e não escreve relatório: nunca um resultado limpo.

Para rodar na sua máquina: `python -m pip install -r backend/requirements.txt -r scripts/porteiro/requirements.txt` e `python -m scripts.baixar_restic build_restic` para o backend; `npm ci` em `frontend/` e `npm ci --ignore-scripts --no-audit --no-fund --legacy-peer-deps --prefix scripts/porteiro/stryker` para a tela. Os testes do próprio arnês rodam com `python -m unittest discover -s scripts/porteiro -t .`, pedem só o `scripts/porteiro/requirements.txt` instalado e não entram no `freios.py --tudo`.

No GitHub, o workflow "Qualidade dos testes" roda a medida em toda PR contra a `main`, do mesmo jeito que os freios: a `main` vai para `porta/`, a PR para `pr/`, e quem mede é `python -E -s -m scripts.porteiro.qualidade` da `main`, com os pisos da `main`. As dependências da PR são instaladas antes e as ferramentas do arnês (as versões travadas em `scripts/porteiro/requirements.txt` e em `scripts/porteiro/stryker/`) por último. O backend e a tela são medidos em jobs separados, e os relatórios ficam como artefatos `qualidade-backend` e `qualidade-tela`. O job "Testes do arnês" roda os testes de `scripts/porteiro` da PR. O check que conta é o job "Qualidade dos testes", que só fica verde quando as duas medidas e os testes do arnês chegam ao fim.

Limite conhecido: os testes são código da PR e rodam na mesma máquina que o arnês, então um teste escrito para enganar o arnês engana a medida. Quem pega isso é a revisão e a auditoria depois do merge, não o arnês.

## Verificação

As skills ficam em `.agents/skills/` (para o Claude Code, uma vez por clone: `mkdir -p .claude && ln -s ../.agents/skills .claude/skills`). Quando usar cada uma:

- `verify-cloakbrowser-manager`: para provar uma mudança no `backend/` ou no `frontend/` como quem usa o app (abrir o Manager, criar e abrir perfil, Configurações, sair), com evidências. É a "Prova real" de uma PR ALTA. Uma PR que muda o que a pessoa vê ou faz também atualiza o mapa em `features/`.
- `verify-trava-entre-macs`: quando a mudança toca a trava entre Macs (`backend/emprestimo.py`, as funções de trava de `backend/pasta_servidor.py`, `backend/servidor_transporte.py`, `backend/liberacao_routes.py`, a ordem das versões em `backend/servidor_restic.py`). Roda o modelo TLA+ em ~35 s.
- `maintain-verification-skill`: depois de merges ou refatorações que mudaram o app sem atualizar `verify-cloakbrowser-manager` (jornadas quebrando por texto ou tela que mudou, funcionalidade nova fora do mapa), ou quando o dono pedir a revisão da skill.
- `maintain-formal-verification-skill`: quando o código coberto por `verify-trava-entre-macs` mudou depois do commit de sincronia registrado nela sem que a skill tenha sido seguida, ou quando um achado (F1, F2) for consertado.

## Pull requests

Toda mudança entra por PR para a `main`; ninguém mescla a própria PR. O corpo segue `.github/PULL_REQUEST_TEMPLATE.md`: `Atenção:` BAIXA, MÉDIA ou ALTA, `Categoria:` (lista em `scripts/freios/categorias.json`) e uma linha `Closes <URL>`, `Parte de <URL>` ou `Sem issue`. O check "Registro da PR" exige, no head exato, uma revisão independente CLEAN (revisor diferente do autor e de quem abriu a PR) e o CI verde. ALTA exige também a seção "Prova real" com a frase PROVADO 100% REAL e o head.

Contam como ALTA, qualquer que seja o corpo: `.github/`, `.githooks/`, `scripts/freios/`, `AGENTS.md`, `CLAUDE.md` e, no backend, `backend/database.py` (banco e migrações), `backend/models.py` (perfis), `backend/browser_manager.py` (lançador do navegador e trava de perfil), `backend/artifacts.py` (sincronização de arquivos do perfil), `backend/runtime.py` (pastas de dados), `backend/main.py` (rotas de perfil) e `backend/requirements.txt` (versão do navegador). Não troque a versão do navegador nem atualize dependências sem pedido do dono: o Dependabot só atualiza GitHub Actions, e a autoria do `dependabot[bot]` só passa em ramo `dependabot/github_actions/` aberto por ele.

## Entrega de prévias web já autenticadas

Antes de enviar qualquer link de prévia web ao usuário, todo agente deve deixar a prévia já autenticada com a conta de teste Pro correspondente ao sistema operacional em que está operando: macOS → Teste-MacBook; Linux → Teste-Linux; Windows → Teste-Windowns.

O login deve estar ativo no navegador e na sessão em que o usuário abrirá o link (incluindo o navegador integrado do Codex, quando usado). Login apenas em Playwright, navegador headless, contexto temporário ou cliente de API não atende à regra. Use uma sessão própria de teste, separada da conta pessoal do Admin, e a opção de manter conectado quando disponível.

Antes de entregar o link, abra ou recarregue a URL exata nesse navegador e confira o nome da conta de teste e a patente Usuário Pro, sem tela de login. Preserve essa sessão para o usuário. Se não for possível autenticar no navegador de entrega ou a conta estiver indisponível, informe o impedimento; não apresente a prévia como pronta nem peça ao usuário que faça login como etapa rotineira.

Leia as credenciais somente do arquivo local privado do sistema (neste Mac, `~/.config/clocap/testes/contas.json`). Nunca inclua e-mail, senha ou token no chat, no link, no repositório ou no vault. Esta regra não autoriza remover a autenticação do produto nem alterar a conta pessoal do Admin.
