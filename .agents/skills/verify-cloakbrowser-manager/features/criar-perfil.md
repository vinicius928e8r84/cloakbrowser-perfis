# Creating a profile

A person presses **New Profile**, types a name in the form (`Profile Name`, placeholder `e.g. Amazon Seller #1`) and presses **Create**. The profile appears in the sidebar, the Todos filter count goes up by one, and the screen turns into **Edit Profile** for that profile. Each profile has its own row in the Manager's database and its own folder inside the data folder, where its browser keeps cookies and history.

## Sub-features

- `perfil-create` New Profile › name › Create; the sidebar row, `Todos <n>`, the Edit Profile heading; the row in `profiles.db` and the profile folder inside the data folder.
- `perfil-edit` **(no journey)** changing name or notes in Edit Profile and saving.
- `perfil-calendario-datas` **Usuário › Dados pessoais › Nascimento e Expiração** usam calendário com as cores dos temas claro e escuro, mês e ano editáveis, navegação por setas e teclado, seleção de dia, **Hoje** e **Limpar data**. O ícone **Limpar Nascimento/Expiração** também zera diretamente o campo; apagar o texto tem o mesmo efeito. A digitação é em `dd/mm/aaaa`, com validação de dias e anos bissextos; o armazenamento continua em ISO, sem horário. Limpar a expiração remove a tag de validade. Jornada `expiracao-usuario`, incluindo `jornada_calendario.py`, com a conta Pro do sistema; evidências `calendario-nascimento-light/dark` e `calendario-expiração-light/dark`.
- `perfil-usuario-expiracao` **Usuário › Dados pessoais › Expiração**, campo opcional de data, salvo como `expiration` em ISO (ano-mês-dia), sem horário. Aceita limpar o valor e rejeita datas inválidas. Ao lado de Dados pessoais, mostra **Válida** em verde quando faltam mais de 30 dias, **Expirando - xD** em amarelo de 30 até 0 dias restantes e **Expirado** em vermelho depois da data de expiração local; sem data não exibe tag. Atualiza automaticamente a contagem e a cor na virada do dia; a diferença usa dias de calendário, sem arredondar horários locais. Jornada `expiracao-usuario`, com conta Pro de teste do sistema.
- `perfil-processos-web` A aba **Processos** fica entre **Contestação** e **Arquivos**. Apresenta diretamente **Usuário**, a quantidade de documentos informados e as linhas **SSN** e **EIN**. Ao lado do andamento há uma seta para baixo que recolhe a lista; recolhida, ela aponta para a direita e o cabeçalho com o andamento continua visível. O andamento desconsidera espaços em branco e acompanha os dados da aba Usuário. Cada linha indica **Pendente**, **Não encontrado** ou **Informado**, sem revelar os números. Clique ou pressione Enter para ver os detalhes e procurar no próprio perfil. As procuras são independentes, sem consulta externa. O histórico é guardado ao salvar o perfil.
- `shopify-2fa` Logins › Shopify › Acesso: a chave gera seis dígitos com renovação a cada 30 segundos, contagem e cópia; recuperação em várias linhas, oculta inicialmente, é guardada ao salvar. A importação de `user.txt` preserva `logins.shopify.recovery_codes`.
- `perfil-verificacao-loja` **Loja → Verificação** permite marcar Verificada e Negada em paralelo, com contagens de 1 a 4 e datas por ocorrência no histórico. Não verificada é uma marcação independente que vem ligada em perfis novos. Salve e reabra o perfil para conferir a persistência. Os testes de `ProfileForm.loja.test.tsx` cobrem contadores, datas diferentes e reabertura.
- `perfil-duplicate` **(no journey)** Duplicate options in the form.
- `perfil-archive` **(no journey)** archiving and unarchiving (`ArchivedProfile`).
- `perfil-tags-search` **(no journey)** tags, the tag filters next to Todos, `Search profiles…`, reordering by drag.

## How to get to it (user POV)

- Sidebar › **New Profile** (bottom). The form opens on the right with `Profile Name`, `Fingerprint Seed` (`Auto (random)`), Proxy, Timezone, Locale and more; only the name is needed.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green.

- **Create (`perfil-create`).** `verificar.py dirigir <run-id> criar-perfil`. Observable: `o formulário New Profile abre`, `o perfil aparece na barra`, `a tela passa a Edit Profile`, `o filtro Todos conta <n+1>`, `a API devolve o perfil novo`, `a linha está no banco da corrida`, `a pasta do perfil fica dentro da pasta de dados`. Evidence: `criar-perfil/01-formulario-preenchido.png`, `02-perfil-criado.png`; `efeitos.json` › `perfil` (id, name, folder). The name is `Verificação <run-id>`, which also checks accents end to end.
- **Edit, duplicate, archive, tags.** No journey yet: add one to `scripts/jornadas.py` (see `SKILL.md` › Drive) before claiming them.
- **Expiração (`perfil-usuario-expiracao`).** Jornada `expiracao-usuario`: confere ausência da tag sem data, Válida aos 31 dias, Expirando em amarelo aos 30/15/1/0 dias e Expirado com data passada. Confere automaticamente as transições 31 → 30 → 29 dias e 0 → expirado na meia-noite local com relógio controlado. Cria perfil pela tela, reabre e confere a data, a tag e a persistência ISO pela API autenticada; limpa, salva e reabre sem tag. Evidências em `expiracao-usuario/`, incluindo `tag-valida`, `tag-expirando`, `tag-expirada`, `expiracao-salva`, `expiracao-limpa` e `efeitos.json`. Não altera o aplicativo instalado.
- **Processos na web (`perfil-processos-web`).** A jornada `processos-web` abre Novo perfil › Manual, confere o avanço de 0 a 2 documentos, abre os detalhes pelo teclado e verifica os resultados das buscas e o retorno do foco. Recolhe a lista pela seta ao lado do andamento, confere a seta para a direita e o andamento visível (`processos-recolhidos`), e reabre. Usa apenas dados fictícios e confirma que a aba exibe a situação sem mostrar os números. Confira também a volta a Contestação e o cancelamento sem salvar.
- **Shopify 2FA (`shopify-2fa`).** `verificar.py dirigir <run-id> shopify-2fa`. Cria um perfil manual pela tela, usa a chave pública RFC 6238 e relógio controlado para conferir código, cópia e renovação, salva a recuperação e reabre o perfil. Confere a persistência por leitura da API, a separação do Outlook e a limpeza do código com chave inválida. Evidências em `shopify-2fa/01-codigo-e-recuperacao.png`, `02-codigo-renovado-recuperacao-revelada.png`, `03-perfil-reaberto.png` e `efeitos.json`. A importação é coberta por `frontend/src/lib/importarSegurancaShopify.test.ts`.

- **Estilo cadastrado da loja (sem jornada automática).** Em Perfil → Loja, o botão desabilitado “Estilo cadastrado” permanece visível ao editar a configuração. “Atualizar loja” aparece ao lado enquanto há diferenças e desaparece ao restaurar os valores originais. A regressão de edição, restauração e envio da configuração é coberta por `EstiloDaLoja.test.tsx`.

## Gotchas

- The journey fills only the name. It never touches `Fingerprint Seed`, Proxy, Timezone, Locale or the launch arguments: those are out of this skill's scope (see `SKILL.md`).
- The profile folder is created on save, but the browser files inside it (`Local State`) appear only after the first Launch.
- A jornada `shopify-2fa` não acessa contas reais nem valida login na Shopify; roda em Chromium com credenciais fictícias e armazenamento isolado no lugar do Chaveiro. O código usa o horário do dispositivo e exige uma chave Base32 válida; códigos de recuperação são fornecidos pela Shopify, não gerados pelo TOTP.
