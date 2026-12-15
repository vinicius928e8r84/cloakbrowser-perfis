# Creating a profile

A person presses **New Profile**, types a name in the form (`Profile Name`, placeholder `e.g. Amazon Seller #1`) and presses **Create**. The profile appears in the sidebar, the Todos filter count goes up by one, and the screen turns into **Edit Profile** for that profile. Each profile has its own row in the Manager's database and its own folder inside the data folder, where its browser keeps cookies and history.

## Sub-features

- `perfil-create` New Profile › name › Create; the sidebar row, `Todos <n>`, the Edit Profile heading; the row in `profiles.db` and the profile folder inside the data folder.
- `perfil-edit` **(no journey)** changing name or notes in Edit Profile and saving.
- `perfil-processos-web` Aba **Processos** entre **Contestação** e **Arquivos**, com quatro seções recolhíveis: **Perfil**, **Logins**, **Usuário** e **Loja**, inicialmente fechadas. **Usuário 0/2** contém **SSN** e **EIN** com ponto vermelho quando o campo está vazio e verde quando está preenchido. Os botões **Detalhes** abrem **Verificar SSN/EIN**, desativados enquanto o usuário define as etapas e a regra de verificação. O avanço do contador e o check final aguardam essas definições. As outras seções continuam vazias. Jornada `processos-web`; validação web com sessão própria de Usuário Pro correspondente ao sistema operacional.
- `shopify-2fa` Logins › Shopify › Acesso: a chave gera seis dígitos com renovação a cada 30 segundos, contagem e cópia; recuperação em várias linhas, oculta inicialmente, é guardada ao salvar. A importação de `user.txt` preserva `logins.shopify.recovery_codes`.
- `perfil-duplicate` **(no journey)** Duplicate options in the form.
- `perfil-archive` **(no journey)** archiving and unarchiving (`ArchivedProfile`).
- `perfil-tags-search` **(no journey)** tags, the tag filters next to Todos, `Search profiles…`, reordering by drag.

## How to get to it (user POV)

- Sidebar › **New Profile** (bottom). The form opens on the right with `Profile Name`, `Fingerprint Seed` (`Auto (random)`), Proxy, Timezone, Locale and more; only the name is needed.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green.

- **Create (`perfil-create`).** `verificar.py dirigir <run-id> criar-perfil`. Observable: `o formulário New Profile abre`, `o perfil aparece na barra`, `a tela passa a Edit Profile`, `o filtro Todos conta <n+1>`, `a API devolve o perfil novo`, `a linha está no banco da corrida`, `a pasta do perfil fica dentro da pasta de dados`. Evidence: `criar-perfil/01-formulario-preenchido.png`, `02-perfil-criado.png`; `efeitos.json` › `perfil` (id, name, folder). The name is `Verificação <run-id>`, which also checks accents end to end.
- **Edit, duplicate, archive, tags.** No journey yet: add one to `scripts/jornadas.py` (see `SKILL.md` › Drive) before claiming them.
- **Processos na web (`perfil-processos-web`).** Jornada `processos-web`: abre Novo perfil › Manual, confere abas e contador inicial, abre Processos, expande e recolhe cada seção, confere os pontos de dados ausentes e os botões Verificar desativados, abre e fecha detalhes de SSN/EIN, confere abertura pelo teclado e volta a Contestação. Evidências em `processos-web/`, incluindo `usuario-ssn-ein`. Os pontos de dados preenchidos e a leitura após reabrir são conferidos com dados fictícios na prévia isolada. Não cadastra processos nem altera o aplicativo instalado.
- **Shopify 2FA (`shopify-2fa`).** `verificar.py dirigir <run-id> shopify-2fa`. Cria um perfil manual pela tela, usa a chave pública RFC 6238 e relógio controlado para conferir código, cópia e renovação, salva a recuperação e reabre o perfil. Confere a persistência por leitura da API, a separação do Outlook e a limpeza do código com chave inválida. Evidências em `shopify-2fa/01-codigo-e-recuperacao.png`, `02-codigo-renovado-recuperacao-revelada.png`, `03-perfil-reaberto.png` e `efeitos.json`. A importação é coberta por `frontend/src/lib/importarSegurancaShopify.test.ts`.

## Gotchas

- The journey fills only the name. It never touches `Fingerprint Seed`, Proxy, Timezone, Locale or the launch arguments: those are out of this skill's scope (see `SKILL.md`).
- The profile folder is created on save, but the browser files inside it (`Local State`) appear only after the first Launch.
- A jornada `shopify-2fa` não acessa contas reais nem valida login na Shopify; roda em Chromium com credenciais fictícias e armazenamento isolado no lugar do Chaveiro. O código usa o horário do dispositivo e exige uma chave Base32 válida; códigos de recuperação são fornecidos pela Shopify, não gerados pelo TOTP.
