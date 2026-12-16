# Configurações

The gear in the header opens the **Configurações** window, with three sections on the left (`Seções das configurações`): **Este Mac** (the Mac's name, the CloakBrowser license key, the data folder and the Manager's version), **Compartilhamento** (whether this Mac uses profile sharing, the server address and the files account, Testar conexão) and **Aquecimento** (the Chave da IA and the warm-up lists). **Salvar** saves and closes, **Cancelar** and the `Fechar` cross close without saving.

## Sub-features

- `config-open` the gear titled `Configurações` opens the dialog `Configurações`; `Fechar` closes it.
- `config-este-mac` `Nome deste Mac` saved with Salvar: it comes back on reopening and is in the data folder's `settings.json`; the data folder shown is the one in use; the field `Chave de licença do CloakBrowser` is present.
- `config-compartilhamento` the section opens with `Usar o compartilhamento neste Mac` (off on a new data folder), `Endereço do servidor`, `Conta de arquivos`, `Testar conexão`. Turning it on needs the server and two Macs: [`compartilhamento-entre-macs.md`](./compartilhamento-entre-macs.md).
- `previa-compartilhamento` **(no journey)** Prévia web optativa. Pro vê armazenamento, versões, sessões da própria conta e atualização automática. O Admin também vê o servidor privado, a versão combinada, os computadores, a recuperação, o monitoramento e os backups de exemplo.
- `config-aquecimento` the section shows `Chave da IA` and the `Aquecimento` lists (`País da lista nova`).
- `cloud-api` Em Configurações → APIs, a conta Pro abre a home da documentação. A jornada usa um token para criar um perfil pessoal nos dados de teste, consultar suas abas, editar e limpar a descrição, compartilhar e mover entre grupos de teste, consultar o aquecimento, conferir no painel uma tag e a fixação feitas pela API, criar uma tarefa, anexar e baixar um arquivo e enviar o perfil de teste para a Lixeira. A emissão seguinte substitui o token anterior da conta. Rode `verificar.py dirigir <run-id> cloud-api` com a conta de teste Pro do sistema provisionada nos dados isolados.
- `permissoes-de-membros` Em Grupos, **Adicionar membro** define se a pessoa pode visualizar, abrir ou gerenciar os perfis existentes. A permissão específica de uma pasta prevalece sobre a do grupo.
- `config-license-key` **(no journey; licensed engine only)** typing a license key and seeing the tier change.
- `config-data-folder` **(no journey)** moving the data folder (`PastaDeDados`).

## How to get to it (user POV)

- Header › gear (`Configurações`) › pick a section on the left.

## Driving it with verificar.py and Playwright

Preconditions: `doctor <run-id>` green.

- **The three sections and saving the name (`config-open`, `config-este-mac`, `config-compartilhamento`, `config-aquecimento`).** `verificar.py dirigir <run-id> configuracoes`. Observable: the dialog opens; Este Mac shows `Nome deste Mac`, the key field and the run's data folder; typing `Mac de verificação` and Salvar closes the dialog, `/api/settings` and `settings.json` have it, reopening shows it; Compartilhamento and Aquecimento open with their headings; Fechar closes. Evidence: `configuracoes/01-este-mac.png`, `02-compartilhamento.png`, `03-aquecimento.png`; `efeitos.json` › `mac_name`.

- **Prévia de Compartilhamento**. Siga o [roteiro isolado](../../../../frontend/previa-compartilhamento/README.md). Entre pelo menu normal de Configurações. Verifique a conta Pro do sistema antes de interagir. Abra Ver sessões, confirme Este navegador e volte com Esc. Confira os dois interruptores e o botão Conferir agora. A visão Admin é testada com dados fictícios no Vitest.

- **Permissões em grupos e pastas**. Rode `verificar.py dirigir <run-id> permissoes-de-membros` com a conta Pro do sistema provisionada nos dados isolados e delegada como dona de **Grupo de demonstração**, com a pasta **Operações**. Cadastre também a conta fictícia **Operador de Demonstração**, com papel `operador`, e-mail `operador@example.test` e sem vínculo com o grupo. A jornada inclui a pessoa no grupo e na pasta pelo painel e confere os dois vínculos registrados.

## Gotchas

- Never type a real license key into the panel in a journey: it would be saved in the run's `settings.json` and in the screenshots. The licensed engine takes its key from the environment ([`../motores.md`](../motores.md)).
- Never tick `Usar o compartilhamento neste Mac` or press Testar conexão in a journey: it talks to the sharing server.
- The secrets that the Manager keeps in the macOS Keychain (the files password, the Chave da IA) go to the run's `chaveiro.json` instead; the journey does not save any.
