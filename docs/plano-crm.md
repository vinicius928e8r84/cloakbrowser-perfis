# Plano: CRM de operação (pessoas, equipes, tarefas e metas)

Status: **aguardando aprovação do dono**. Nada foi codado, commitado ou publicado.
Autor: Multilogin Backend. Base lida: branch `interface/secoes-perfil`, head `1d778e1d`.
Identidade escolhida pelo dono: **opção B, login por pessoa**.

---

## 1. Objetivo

Dar ao CloakBrowser Perfis gestão de pessoas, equipes, tarefas e metas, com
conversa entre equipes e acesso por perfil, transformando o gerenciador de
perfis em CRM de operação.

O pedido do dono, em uma frase: a equipe precisa ver o que fazer, quem faz,
quando vence, e chegar ao perfil a partir da tarefa, sem virar todo mundo o
mesmo usuário.

## 2. Por que isso não é só tela

O sistema hoje não tem "quem é você" no servidor:

| Hoje | Consequência |
|---|---|
| `AUTH_TOKEN` único, cookie `auth_token` (`backend/main.py:98-130`) | Todo mundo que abre é a mesma pessoa para o backend |
| Pessoas em `localStorage` (`frontend/src/lib/localGroups.ts`) | Some ao trocar de máquina, não há dono de nada |
| Tarefas, Metas, Lojas, Documentos vazias (`HomePerfis.tsx:202`) | Não existe onde registrar |
| `profiles` não tem dono, só `creator_ip` e `origin_os` | Não há como liberar um perfil para alguém |
| SQLite `profiles.db`, `sqlite3` puro, sem ORM | Toda migração é aditiva e escrita na mão |

Portanto a Fase 1 é identidade e pessoas. Sem isso, tarefa não tem responsável
de verdade e permissão por perfil não existe.

## 3. Fora de escopo (declarado agora)

- Telas e componentes: são do Multilogin Frontend, que consome o contrato da seção 6.
- E-mail, convite por e-mail, "esqueci a senha" com envio, notificação push.
- Login social, SSO, 2FA. Ficam para depois; o banco já nasce compatível.
- Migrar os **grupos** de perfis (`localGroups.ts`, chave `cloakbrowser.home.groups.v1`).
  Grupo é organização visual de perfil, não equipe de pessoas. Continua local nesta iniciativa.
- Catálogo de tags local. Fica como dívida conhecida.
- Banco central/VPS. Ver risco R1: o CRM só conversa entre máquinas que apontam para o mesmo banco.

---

As seções 4 a 6 descrevem o [modelo de dados, as permissões e o contrato da API](plano-crm-dados-e-api.md).

## 7. Cuidados obrigatórios

### 7.1 Credencial nunca em tarefa ou comentário

Regra do produto: tarefa, comentário e meta **não são** lugar de senha, cookie,
token, chave ou proxy com credencial. `profile_access` resolve o acesso, sem
copiar dado sensível.

Proteção no servidor, em `backend/tarefas.py`, ao gravar `titulo`, `descricao`,
`texto` e `observacao`: recusa 422 com mensagem clara quando o texto parece conter

- URL de proxy com usuário e senha (`user:pass@host`),
- chave no formato `sk-...` ou `Bearer ...`,
- bloco com `password=` / `senha=` seguido de valor,
- sequência longa de caracteres aleatórios que casa com formato de token de sessão.

A checagem é sobre formato conhecido, não sobre palavras, para não bloquear texto
normal. Mensagem: "Isso parece uma credencial. Guarde a credencial no perfil, não na tarefa."
Nada do texto recusado é gravado em log.

### 7.2 Permissão por perfil e isolamento

- Toda rota de tarefa, evento, link e meta passa por `acesso_perfis.py`.
- Teste obrigatório: pessoa A não enxerga tarefa, link nem comentário de pessoa B
  quando não compartilham perfil, equipe ou responsabilidade.
- Resposta de tarefa nunca serializa conteúdo de perfil: só `id`, `kind` e `rotulo`.
- Nenhum endpoint novo expõe `proxy`, `launch_args`, `extension_paths` ou `user_data_dir`.
- Chaveiro, chave de IA e senhas continuam como estão. CRM não lê chaveiro.

### 7.3 Migração do `localStorage` com aviso

O que existe hoje em `localGroups.ts`: `users` (nome, e-mail), `members` (equipe por
grupo) e catálogo de tags. Proposta:

1. Na primeira abertura depois da Fase 1, o frontend lê `users` e chama
   `POST /api/pessoas/importar` com `simular: true`.
2. Se houver algo a importar, mostra um aviso com a lista e dois botões:
   "Importar N pessoas" e "Agora não".
3. Com o aviso aceito, importa com `simular: false`. E-mail repetido é ignorado e
   aparece no relatório, nunca sobrescrito.
4. O `localStorage` **não é apagado**. Fica intacto até o dono confirmar que a
   importação ficou certa; depois disso um botão explícito "Remover lista local"
   limpa só a chave `users`.
5. Nada de importação automática silenciosa, e nada de sobrescrever senha de conta
   existente.

### 7.4 Segurança operacional

- Sessão em cookie `httponly`, `samesite=strict`, `secure` em HTTPS, como hoje.
- Login com limite simples em memória (5 tentativas por e-mail a cada 5 minutos)
  para não virar oráculo de senha. Sem dependência nova.
- Reset de senha sem e-mail: o admin define senha temporária e a pessoa troca no
  primeiro acesso (`deve_trocar_senha`).
- Log nunca imprime e-mail e senha juntos, nem token.

---

## 8. Fases e PRs

Ordem mantida: backend puro, ligações e acesso, metas e histórico. Identidade B
desde a Fase 1. Cada PR sai com testes próprios, abaixo dos limites do Freios
(1000 linhas e 20 KB por arquivo), sem dependência nova e sem tocar em
`scripts/freios/`, `.github/` nem `package-lock.json`.

### Fase 1: identidade e pessoas (PR 1)

Entrega: login por pessoa, sessões, CRUD de pessoas e equipes, importação do
`localStorage`. Nenhuma tela quebra: sem `AUTH_TOKEN` e sem pessoas, o app continua
aberto exatamente como hoje.

Arquivos previstos:

| Arquivo | Papel | Linhas estimadas |
|---|---|---|
| `backend/pessoas_senha.py` | hash scrypt, verificação, política | ~90 |
| `backend/sessoes.py` | criar, validar, renovar, revogar, limpar vencidas | ~140 |
| `backend/pessoas.py` | CRUD e validação de e-mail | ~180 |
| `backend/equipes.py` | CRUD e membros | ~130 |
| `backend/auth_routes.py` | login, logout, status, senha, sessões, primeiro admin | ~200 |
| `backend/pessoas_routes.py` | rotas de pessoas, equipes e importação | ~220 |
| `backend/database.py` | `_create_crm_tables()` chamada em `init_db` | +40 |
| `backend/main.py` | registrar router e middleware por pessoa | +60 |
| `backend/tests/test_auth_pessoa.py` | login, sessão, expiração, revogação, limite | ~220 |
| `backend/tests/test_pessoas.py` | CRUD, e-mail único, último admin, importação | ~180 |
| `backend/tests/test_equipes.py` | membros e regras | ~120 |

Critérios de aceite:

1. Com `AUTH_TOKEN` no ambiente, tudo que funciona hoje continua funcionando e o
   token vale como admin.
2. Sem `AUTH_TOKEN` e sem pessoas, `GET /api/auth/status` responde `modo: aberto`.
3. Criado o primeiro admin, `/api/pessoas` passa a exigir sessão.
4. Login errado responde 401 e não revela se o e-mail existe.
5. Logout invalida a sessão no servidor; usar o mesmo cookie depois dá 401.
6. Desativar pessoa derruba as sessões dela imediatamente.
7. Importação com e-mail repetido não altera a pessoa existente.
8. `pytest backend/tests` inteiro verde.

### Fase 2: tarefas, links e acesso por perfil (PR 2)

Entrega: `owner_person_id`, `profile_access`, CRUD de tarefas, eventos, links com
perfil, e o filtro de visibilidade derivado.

| Arquivo | Papel | Linhas estimadas |
|---|---|---|
| `backend/acesso_perfis.py` | matriz única de visibilidade e permissão | ~200 |
| `backend/tarefas.py` | CRUD, estados, ordem, validação de credencial | ~280 |
| `backend/tarefas_routes.py` | rotas de tarefas, eventos e links | ~260 |
| `backend/acesso_routes.py` | dono e liberação de perfil | ~120 |
| `backend/profile_schema.py` | coluna `owner_person_id` e migração aditiva | +30 |
| `backend/tests/test_acesso_perfis.py` | matriz de papéis e isolamento | ~240 |
| `backend/tests/test_tarefas.py` | CRUD, estados, ordem, 404 de invisível | ~260 |
| `backend/tests/test_tarefa_link.py` | link 403 sem acesso, filtro de resposta | ~140 |

Critérios de aceite:

1. Perfis antigos ficam com `owner_person_id NULL` e ninguém perde acesso.
2. Operador sem `profile_access` recebe 404 na tarefa e 403 no link.
3. Tarefa de equipe aparece para todos os membros ativos da equipe.
4. Mover para `feito` preenche `concluido_em` e grava evento `mudanca`.
5. Texto com proxy `user:pass@host` é recusado com 422 e nada é gravado.
6. Resposta de tarefa não contém campo de perfil além de `id`, `kind` e `rotulo`.
7. `pytest backend/tests` inteiro verde.

### Fase 3: metas, notificações e automatismos (PR 3)

Entrega: metas com histórico, feed de notificações, e as primeiras tarefas
automáticas que usam o que o sistema já sabe.

| Arquivo | Papel | Linhas estimadas |
|---|---|---|
| `backend/metas.py` | CRUD, percentual, snapshots | ~200 |
| `backend/metas_routes.py` | rotas de metas e progresso | ~150 |
| `backend/notificacoes.py` | feed derivado de eventos, cursor | ~180 |
| `backend/notificacoes_routes.py` | rotas do feed | ~90 |
| `backend/automacoes_crm.py` | regras que criam tarefa ou evento | ~220 |
| `backend/tests/test_metas.py` | alvo zero, percentual, snapshot | ~180 |
| `backend/tests/test_notificacoes.py` | cursor, menção, item invisível não vaza | ~160 |
| `backend/tests/test_automacoes_crm.py` | perfil parado, prazo vencido | ~160 |

Automatismos iniciais, todos desligados por padrão e ligados em Configurações:

- perfil sem abrir há N dias gera tarefa para o dono do perfil,
- tarefa com prazo vencido gera evento `automatico` e notificação `prazo`,
- meta do mês com menos de X% na metade do período gera tarefa para o responsável.

Cada automação roda no máximo uma vez por dia por alvo, com marca em tabela
própria, para não inundar a fila. Nada de cron externo: usa o agendador que o
projeto já tem (`backend/rotinas.py`).

Critérios de aceite:

1. Meta com `alvo = 0` devolve `percentual null`, sem erro 500.
2. Snapshot aparece no histórico com valor e autor.
3. Notificação de tarefa invisível não aparece para quem não vê a tarefa.
4. Cursor de leitura avança e não repete item já lido.
5. Automação desligada não cria nada; ligada, cria uma vez por dia.
6. `pytest backend/tests` inteiro verde.

### Depois (não é PR desta iniciativa)

- Telas: Multilogin Frontend consome este contrato, com mudança de contrato passando pelo Big Boss.
- Migrar catálogo de tags e grupos para o servidor.
- Convite por e-mail, 2FA, login social.

---

## 9. Riscos

| # | Risco | Impacto | Mitigação |
|---|---|---|---|
| R1 | Cada Mac tem seu `profiles.db`; pessoas criadas num Mac não aparecem em outro | Alto: sem banco comum o CRM não conversa entre equipes | Decidir o desenho de servidor central antes da Fase 2. Já existe `pasta_servidor` e compartilhamento entre Macs para reaproveitar |
| R2 | Trocar autenticação quebra Docker, scripts de prova e fluxo do sócio | Alto | `AUTH_TOKEN` vira token de máquina admin; `modo aberto` sem pessoas e sem token; testes de compatibilidade na Fase 1 |
| R3 | Migração de `localStorage` sobrescrevendo pessoa real | Médio | `simular` antes de gravar, e-mail repetido ignorado, chave local preservada |
| R4 | Contrato de API muda depois que o Frontend começou | Médio | Contrato da seção 6 é o congelado para esta iniciativa; mudança passa pelo Big Boss |
| R5 | Permissão implementada em rota solta, com furo entre telas | Alto | Uma função só (`acesso_perfis.py`) e teste de isolamento por rota |
| R6 | Política de senha sem e-mail deixa gente trancada | Médio | Admin reseta, `deve_trocar_senha`, e o `AUTH_TOKEN` como saída de emergência |
| R7 | Freios reprovando por tamanho de arquivo | Baixo | Arquivos abaixo de 300 linhas, limites atuais respeitados |

## 10. Decisões que este plano fixa

1. Identidade B: tabela `sessions`, e-mail e senha, token por pessoa, cookie igual ao de hoje.
2. Hash com `scrypt` da biblioteca padrão, sem dependência nova.
3. `AUTH_TOKEN` continua como token de máquina admin.
4. Pessoas, equipes, tarefas, eventos, links e metas moram no servidor. `localStorage` só como origem de importação.
5. Perfil antigo fica sem dono, visível a admin. Ninguém perde acesso.
6. Visibilidade derivada: responsável, equipe, perfil liberado.
7. Credencial nunca entra em tarefa, comentário ou meta; o servidor recusa por formato.
8. Importação do `localStorage` é sempre avisada e nunca sobrescreve.
9. Papéis: `admin`, `operador`, `leitor`.

## 11. O que precisa do dono

1. **Aprovar este plano** para as três fases começarem.
2. **Servidor central (R1)**: o CRM deve conversar entre Macs com bancos separados? Se sim, o desenho de banco comum precisa vir antes da Fase 2. Se cada um opera só no próprio Mac, o plano segue como está.
3. **Expiração de sessão**: 30 dias renováveis é o padrão proposto. Confirmar ou trocar.
4. **Nomes na interface**: `a_fazer`, `fazendo` e `revisao` viram que rótulos na tela? É decisão do Frontend, mas o valor técnico é este.

---

## 12. Nota de implementação (backend entregue, sem commit)

O backend das três fases foi escrito na árvore de trabalho da branch
`interface/secoes-perfil`, no head `1d778e1d`, e ainda não foi commitado.

### O que mudou em relação a este plano

1. **Login por pessoa não é exigido.** A pedido do dono, o app continua aberto:
   sem sessão e sem `AUTH_TOKEN`, a pessoa atual é "Acesso local" com papel
   `admin`. Todo o código de permissão existe e é testado, mas só vale quando
   alguém entra com conta. Fechar o login depois é uma linha de configuração.
2. **Rotas de login em `/api/sessao`**, não em `/api/auth/login`, para não colidir
   com o login por token que já existe em `main.py`. `AUTH_TOKEN` continua
   valendo como token de máquina com papel `admin`.
3. **Tabelas criadas em `backend/crm_banco.py`**, chamado por `database.init_db()`,
   para não engordar `database.py`.
4. **`task_events` ganhou `alvo_id`**, usado por `atribuida` e `mencao`, que é o
   que alimenta o feed de notificações.
5. **Automações**: rodam quando `/api/notificacoes` é lido e por
   `POST /api/automacoes/rodar` (admin). Ficam desligadas por padrão
   (`crm_automacoes.ligado` em Configurações) e nunca repetem no mesmo dia.
6. **Importação do navegador** cria a pessoa sem senha utilizável: o
   administrador define uma senha temporária depois. E-mail repetido é ignorado.

### Dívidas conhecidas

- `GET /api/profiles` ainda lista todos os perfis, sem filtro por `profile_access`.
  Mudar isso altera contrato que o Frontend já consome, então fica para uma PR
  combinada.
- `backend/tarefas.py` está em 18,5 KB de 20 KB: dividir antes de crescer mais.
- Grupos e catálogo de tags seguem no `localStorage`, fora desta iniciativa.
