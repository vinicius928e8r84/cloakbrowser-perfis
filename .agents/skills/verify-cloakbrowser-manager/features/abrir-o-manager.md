# Opening the Manager

A person opens CloakBrowser Manager and sees, on the left, the profile sidebar with a search field, the Todos filter and the **New Profile** button at the bottom, and on the right the empty view. With no license key the empty view says `No license key set` and points to Settings; with a key it says `Select a profile or create a new one`. The header carries the license badge (`No key` without one), the Configurações gear and the power button that quits.

## Sub-features

- In **Perfis**, click one or more tags in the filter strip. Each selected tag stays raised in place. The list includes every profile with at least one selected tag, once. Click a tag again to deselect it. Clearing the last tag restores all profiles matching the other filters.

- On the web and in the desktop app, **Atualizar página** sits to the right of **Sistema online**. It turns once, then reloads the current page. With reduced motion enabled, it reloads immediately.

- `abrir-first-screen` the sidebar (`Profile sidebar`), `No profiles yet` with an empty data folder, **New Profile**, the header buttons titled `Configurações` and `Sair do Manager (para o servidor)`.
- `abrir-no-key` the empty view without a key: `No license key set`, `Enter a key in Settings…`; the header badge `No key`.
- `abrir-with-key` the empty view with a key: `Select a profile or create a new one` (licensed engine only).
- `abrir-fresh-data` from an empty data folder the Manager creates `profiles.db` in it and reports `runtime_mode: native`, `viewer_mode: native-window`.

## How to get to it (user POV)

- Open the Manager (the app on Mac/Windows, or `python run.py` and `http://127.0.0.1:8080`). The panel is the first and only screen.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green after `subir`; data folder empty.

- **First screen, no key (`abrir-first-screen`, `abrir-no-key`, `abrir-fresh-data`).** `verificar.py dirigir <run-id> abrir-app`. Observable: `OK` for the sidebar, New Profile, Configurações, the quit button, `No profiles yet`, `a vista vazia diz 'No license key set' (licença: none)`, the run's data folder from `/api/settings`, `profiles.db` in it, native mode. Evidence: `abrir-app/01-tela-inicial.png`; `efeitos.json` › `status`.
- **With a key (`abrir-with-key`).** Same command on a run started with `subir <run-id> --motor licenciado`. The journey picks the text by the license tier in `/api/status`, so the line becomes `a vista vazia diz 'Select a profile or create a new one' (licença: pro)`; `efeitos.json` › `status.binary_version` names the engine.

## Gotchas

- The test engine has no key on purpose, so `No key` and `No license key set` are what it must show; they are not a failure.
- On Linux the helper reports the host as `macos` (the Manager has no native Linux mode, only Docker): the screen is the Mac one.
- The first `GET /api/status` after start can take seconds while the Manager checks the engine; `subir` only says `pronto` after it answers.

## Padrão visual do painel web

Na instância isolada, entre com a conta Pro de teste do sistema e confira a patente após recarregar. Prepare perfis, um grupo, tarefas e uma operação de demonstração. Faça as verificações nos dois temas, em 1440, 768 e 390 px de largura.

- Em Perfis, confira que a busca e os botões com texto medem 40 px de altura, com raio de 10 px. Ações por ícone medem 32 px com raio de 8 px. Confira o foco com Tab, troque entre lista e grade e abra o seletor de grupos.
- Em Tarefas, abra um cartão e depois uma nova tarefa. Compare o rodapé com os de Metas e Documentos. Confira se as ações continuam acessíveis após rolar.
- Abra um perfil e role Preferências. O cabeçalho deve ficar acima das abas. No celular, escolha Loja no seletor de seções, abra Produtos e edite o primeiro produto. Feche sem salvar.
- No Financeiro de demonstração, confira os valores no resumo e abra Receitas e Despesas. A tabela pode rolar internamente. A página deve manter a largura da janela. Com o calendário aberto em Adicionar receita, um clique em Cancelar fecha o diálogo.
- Confira o seletor de seções nas Configurações do celular. Nas setas de Opções da conta, ao lado do nome na barra lateral, abra Índice de telas, troque o tema no Guia visual e compare os códigos da paleta com as amostras. Teste os botões de Componentes sem enviar dados.

## Hierarquia e menus do painel

Em Perfis, selecione dois perfis e abra os três pontos à direita da contagem. Confira Aquecer, Gerar loja, Publicar loja, Mover, Aplicar tags e Excluir conforme as permissões. Nas ações de loja, confira os domínios e as pendências por perfil. Cancele antes de gerar ou publicar em lojas reais. Com respostas simuladas, confirme o lote e verifique os resultados individuais. Excluir pede confirmação para enviar à lixeira; cancelar mantém a seleção.

- Em Perfis, abra o seletor de grupos e pastas. Expanda um grupo e selecione uma pasta para acessar seus perfis. Confira o ícone de pastas empilhadas no grupo, o ícone de pasta simples no destino, o botão Nova pasta e o campo Nome da primeira pasta ao criar um grupo.
- Crie uma tag na lista Perfis, outra em uma pasta e outra pelo editor de tags de um perfil. Confirme que as duas primeiras aparecem apenas nos filtros das respectivas listas, que a terceira fica no perfil e que uma pasta vizinha tem seu próprio conjunto de tags após recarregar.
- Em Perfis, abra os três pontos da primeira e da última linha. Verifique a posição, os separadores, o foco com as setas e a volta com Escape. Teste também o clique fora. A ação de mover para a lixeira fica em vermelho. Não a execute.
- Confira Equipe e Lojas na barra lateral. Sync e Marketing podem ser recolhidos. Pixel abre diretamente. Em Documentos, a linha abre os detalhes.
- Em Arquivos do perfil de teste, expanda e recolha as pastas. Confira tamanho, download e a prévia de um anexo de demonstração. Em Processos, verifique as duas linhas e o progresso sem expansão prévia.
- Nas Configurações, confira Grupos e suas pastas, o menu de cada pasta e o formulário de criação. Compare o azul dos botões ativos Novo perfil, Novo grupo e Criar grupo. Cancele sem salvar.
- Em Operações e em Membros, abra e feche os menus sem alterar dados. Confira os campos dos formulários de tarefa, meta e membro antes de qualquer interação.
- Em Tarefas, abra Nova tarefa e expanda Grupo. Confira uma linha por destino, com o nome do grupo na opção da raiz e “Grupo / Pasta” nas opções das subdivisões. Selecione uma subdivisão e confira o caminho no campo.
- Em Membros, compare a lista de **Todos os grupos** com as opções do seletor superior. As duas incluem grupos com outra pessoa convidada na raiz ou em uma pasta acessível. Confira que o dono fica fora da lista de membros de cada grupo e que cada cartão tem borda própria, com as mesmas medidas ao selecionar o grupo individualmente. Use um grupo vazio e outro com apenas a conta da sessão para conferir que ambos ficam ocultos. Busque pelo nome do grupo e pelo nome e e-mail de um membro. Selecione um grupo e repita a busca para conferir que só nome e e-mail de membros retornam resultados. Abra e feche a janela de adicionar membro pelo ícone no cabeçalho do grupo e pelo ícone na pasta. Com dois membros no grupo e dois na mesma pasta, confira que a única linha separa os membros do grupo das pastas.

## Calendários e campos compartilhados

- No perfil de teste, abra Usuário e compare Nascimento e Expiração com os calendários do Financeiro, de tarefas e de metas. Confira o campo dd/mm/aaaa, os atalhos Hoje e Limpar data e a escolha do mês e do ano. Digite 29022032 e depois 29022031. Só a primeira data é válida.
- Em Financeiro, selecione Personalizado no filtro de período. Confira se a Data final bloqueia dias anteriores à Data inicial, inclusive ao digitar. Aplique um intervalo válido e reabra pelo botão com as datas. Cancele e confira que o intervalo aplicado foi mantido.
- Em Receitas e Despesas, abra Vencimento no formulário de criação e Data efetiva ao editar um lançamento concluído. A data efetiva bloqueia o futuro. Teste a lista de Origem e a de Conta. Em uma nova despesa, digite um nome, selecione Pix e abra Adicionar conta. Escape deve fechar só essa janela e manter o nome digitado. Cancele sem alterar os lançamentos.
- Confira Prazo em Nova tarefa, nos detalhes de uma tarefa e em Nova meta. Nos detalhes há gravação automática. Teste ali apenas a abertura e o fechamento. Com Alt e seta para baixo, abra o calendário. Use as setas, atravesse o fim do mês e confira a volta do foco com Escape sem fechar o formulário.
- Repita com os dois temas, em tela estreita e larga. Confira se as listas e o calendário ficam dentro da janela. Com a lista de meses aberta, Escape fecha primeiro a lista. Verifique também Limpar busca e o retorno do foco em Perfis e Tarefas. Teste copiar e mostrar usando apenas valores fictícios.

## Abertura para baixo e controles equivalentes

- Em 1440 × 900, 1024 × 580, 390 × 690 e 320 × 544, abra o primeiro e o último menu de três pontos de Perfis, a lista de grupos e o sino. A borda superior do painel fica abaixo do controle. Quando faltar altura, role o conteúdo até a última opção e confira que a página de fundo permanece parada. Teste Início, Fim e Escape.
- No período personalizado do Financeiro, abra os dois calendários e, em cada um, abra a lista de meses. Os dois níveis abrem para baixo. A lista e o calendário têm rolagens independentes. Mês, ano e cabeçalho dos dias continuam visíveis. Confira também Expiração no perfil e Prazo em tarefas e metas.
- Abra Desempenho da operação, as preferências avançadas do perfil e uma pasta de Arquivos. Confira a rolagem da área expandida, o cabeçalho e a ausência de barras extras em seções curtas. Abra Renomear pasta e Editar nome de um anexo ou de um item de subpasta. Confira o nome inicial e cancele sem salvar.
- No índice de telas, abra Componentes. Compare as abas, o filtro de Perfis, os interruptores e os controles de seleção com os de Tarefas, Loja e Financeiro. Teste setas, Início e Fim nas abas e compare os estados marcado, desmarcado, parcial e bloqueado das opções.

## Medidas do painel

- Compare Perfis, Tarefas, Metas, Lojas, Financeiro, Configurações, editor de perfil e Documentos nas larguras 1440, 768 e 390. Os títulos devem começar no mesmo recuo do conteúdo. Confira a escala de tipografia e a seção Espaçamentos e alturas no Guia visual.
- Abra Configurações pelo nome na barra lateral. A seção Usuário deve começar pelos dados da conta sem o botão Minha conta. Volte à barra lateral e abra as setas ao lado do nome. Teste o retorno do foco ao fechar e o acesso ao Índice de telas.
- Compare Identificação e Conexão no perfil. Em Nova tarefa e Nova receita, percorra os campos com Tab. Confira se os rótulos ficam acima dos campos e as ações permanecem acessíveis ao rolar. Abra o calendário e a lista de meses, e repita em uma janela baixa.

## Janelas do painel

- Em **Componentes → Janelas**, abra os três exemplos. Confira as larguras máximas de 440, 540 e 680 px, o título à esquerda e **Fechar** no canto superior direito.
- Altere um nome e cancele. Ao reabrir, confira o valor original. Salve um nome novo e verifique a mudança apenas no exemplo. O foco retorna ao botão que abriu a janela.
- Em **Financeiro → Despesas**, abra **Adicionar despesa** e **Adicionar conta**. Pressione Escape e confira que a despesa continua aberta com seus campos preservados.
- Confira o rodapé de formulários e confirmações nos dois temas. **Cancelar** precede a ação principal. Em telas estreitas, os botões podem ocupar linhas separadas. Em telas baixas, role até o fim e verifique que nenhuma ação cobre os campos.
