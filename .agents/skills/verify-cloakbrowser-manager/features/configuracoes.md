# Configurações

The gear opens **Configurações**. In **Software**, the sections are **Este Mac** (computer name and license), **Sistema** (version and updates) and **Armazenamento** (data directory, profiles and attachments). Admin also sees **Compartilhamento** below. **Salvar** saves and closes, and **Cancelar** and **Fechar** close without saving.

## Sub-features

- `config-open` the gear titled `Configurações` opens the dialog `Configurações`; `Fechar` closes it.
- `config-este-mac` `Nome do computador` saved with Salvar: it comes back on reopening and is in the data folder's `settings.json`; the data folder shown is the one in use; the field `Licença do CloakBrowser` is present.
- `config-compartilhamento` Admin sees Compartilhamento below Armazenamento. Servidor privado starts collapsed and can be opened to show `Usar o compartilhamento neste Mac` (off on a new data folder), `Endereço do servidor`, `Conta de arquivos`, `Testar conexão`. Turning it on needs the server and two Macs: [`compartilhamento-entre-macs.md`](./compartilhamento-entre-macs.md).
- `previa-compartilhamento` **(no journey)** Prévia web optativa. Pro vê Este Mac, Sistema e Armazenamento em Software. A compilação de teste permite simular download e reinstalação com uma versão fictícia. O Admin também vê o servidor privado, a versão combinada, os computadores, a recuperação, o monitoramento e os backups de exemplo.
- `config-aquecimento` the section shows `Chave da IA` and the `Aquecimento` lists (`País da lista nova`).
- `cloud-api` Em Configurações → APIs, a conta Pro abre a home da documentação. A jornada usa um token para criar um perfil pessoal nos dados de teste, consultar suas abas, editar e limpar a descrição, compartilhar e mover entre grupos de teste, consultar o aquecimento, conferir no painel uma tag e a fixação feitas pela API, criar uma tarefa, anexar e baixar um arquivo e enviar o perfil de teste para a Lixeira. A emissão seguinte substitui o token anterior da conta. Rode `verificar.py dirigir <run-id> cloud-api` com a conta de teste Pro do sistema provisionada nos dados isolados.
- `venice-ia` Em **Configurações → APIs**, adicione uma chave válida em **Venice AI**. Em **Modelos**, confira o grupo Venice AI em **Cérebro**, **Aquecimento**, **Copys**, **Imagem** e **Vídeo**, filtrado por tipo. Confira que as APIs começam recolhidas e que Venice AI abre apenas os provedores, também recolhidos. Abra um provedor, salve um modelo e reabra o seletor. Confira a seleção e os grupos recolhidos. Faça a verificação com uma sessão Pro isolada e o Chaveiro do Mac. Preserve a chave fora das evidências.
- `permissoes-de-membros` Uma amizade aceita em **Configurações → Amigos** habilita a inclusão no grupo ou na pasta e o compartilhamento de um perfil individual. **Membros** conta amigos e vínculos visíveis. Em Grupos, **Adicionar membro** define se a pessoa pode visualizar, abrir ou gerenciar os perfis existentes. A permissão específica de uma pasta prevalece sobre a do grupo.
- `config-modelo-agente` Em **Configurações → Modelos**, A ordem é **Cérebro**, **Aquecimento**, **Copys**, **Imagem**, **Vídeo** e **Arquivos**. Escolha um modelo em **Cérebro**, reabra a seção e confira a persistência. Em **Arquivos**, escolha um modelo de texto para os capítulos dos PDFs e confira que **Copys** não mudou. Limpe a escolha para voltar a usar o modelo de Copys. Jornada: `verificar.py dirigir <run-id> modelo-agente`, com a conta Pro do sistema provisionada nos dados isolados.
- `config-license-key` **(no journey; licensed engine only)** typing a license key and seeing the tier change.
- `config-data-folder` **(no journey)** moving the data folder (`PastaDeDados`).

## How to get to it (user POV)

- Header › gear (`Configurações`) › pick a section on the left.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green.

- **The settings sections and saving the name (`config-open`, `config-este-mac`, `config-compartilhamento`, `config-aquecimento`).** `verificar.py dirigir <run-id> configuracoes`. Observable: the dialog opens; Este Mac shows `Nome do computador`, the key field and the run's data folder; typing `Mac de verificação` and Salvar closes the dialog, `/api/settings` and `settings.json` have it, reopening shows it; Compartilhamento and Aquecimento open with their headings; Fechar closes. Evidence: `configuracoes/01-este-mac.png`, `02-compartilhamento.png`, `03-aquecimento.png`; `efeitos.json` › `mac_name`.

- **Canais reais**. Sem a prévia simulada, em Software → Sistema, verifique o Clocap empacotado sem Tailscale. Confira a versão estável e a opção beta. Com instalação automática desligada, uma versão opcional deve oferecer as notas e Atualizar agora no Mac ou download manual no Windows/Linux. Consulte o Vinicius: somente os cinco últimos títulos da main devem aparecer, sem disparar instalação. Teste a troca apenas em cópia descartável com dados isolados.
- **Cartão de atualização**. Compile com `VITE_PREVIA_ATUALIZACAO=1 npm run build --prefix frontend`. Rode `verificar.py dirigir <run-id> cartao-de-atualizacao` com a conta Pro do sistema provisionada nos dados isolados. A jornada abre Software, aciona o interruptor pelo teclado, confere os temas claro e escuro, mede o recuo em 390 px e conclui a atualização simulada.

- **Prévia de Compartilhamento**. Siga o [roteiro isolado](../../../../frontend/previa-compartilhamento/README.md). Entre pelo menu normal de Configurações. Verifique a conta Pro do sistema antes de interagir. Abra Ver sessões, confirme Este navegador e volte com Esc. Confira os dois interruptores e o botão Conferir agora. A visão Admin é testada com dados fictícios no Vitest.

- **Permissões em grupos e pastas**. Rode `verificar.py dirigir <run-id> permissoes-de-membros` com a conta Pro do sistema provisionada nos dados isolados e delegada como dona de **Grupo de demonstração**, com a pasta **Operações**. Cadastre também a conta fictícia **Operador de Demonstração**, com papel `operador`, e-mail `operador@example.test` sem vínculo com o grupo e com uma solicitação de amizade pendente enviada à conta Pro. Provisione também um perfil pessoal da conta Pro chamado **Perfil avulso de demonstração**. A jornada verifica o contador zero, aceita a amizade, inclui a pessoa no grupo e na pasta e compartilha o perfil avulso pelo painel.

## Gotchas

- Never type a real license key into the panel in a journey: it would be saved in the run's `settings.json` and in the screenshots. The licensed engine takes its key from the environment ([`../motores.md`](../motores.md)).
- Never tick `Usar o compartilhamento neste Mac` or press Testar conexão in a journey: it talks to the sharing server.
- The secrets that the Manager keeps in the macOS Keychain (the files password, the Chave da IA) go to the run's `chaveiro.json` instead; the journey does not save any.
