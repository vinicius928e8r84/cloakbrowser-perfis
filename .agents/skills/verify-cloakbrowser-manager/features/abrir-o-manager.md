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
- Confira o seletor de seções nas Configurações do celular. Em Minha conta, abra Índice de telas, troque o tema no Guia visual e compare os códigos da paleta com as amostras. Teste os botões de Componentes sem enviar dados.

## Hierarquia e menus do painel

- Em Perfis, abra os três pontos da primeira e da última linha. Verifique a posição, os separadores, o foco com as setas e a volta com Escape. Teste também o clique fora. A ação de mover para a lixeira fica em vermelho. Não a execute.
- Confira Equipe e Lojas na barra lateral. Sync e Marketing podem ser recolhidos. Pixel abre diretamente. Em Documentos, a linha abre os detalhes.
- Em Arquivos do perfil de teste, expanda e recolha as pastas. Confira tamanho, download e a prévia de um anexo de demonstração. Em Processos, verifique as duas linhas e o progresso sem expansão prévia.
- Nas Configurações, confira Grupos e suas subdivisões, o menu de cada pasta e o formulário de criação. Compare o azul dos botões ativos Novo perfil, Novo grupo e Criar grupo. Cancele sem salvar.
- Em Operações e em Membros, abra e feche os menus sem alterar dados. Confira os campos dos formulários de tarefa, meta e membro antes de qualquer interação.
