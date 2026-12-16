# Portal web de sincronização

O site da nuvem mantém os perfis, grupos, versões, dispositivos e planos em um serviço próprio com autenticação central. A compilação em `frontend/portal` não envolve o Manager.

## Sub-features

- Criar grupo, cadastrar perfis, editar, reservar e restaurar versões.
- Acompanhar armazenamento, sessões, validade e sincronização.
- Login único de cliente e ausência de painel administrativo. A manutenção da VPS é externa ao portal.
- Em Meu perfil, clientes veem Servidor HTTPS. O Admin pode alternar entre Servidor HTTPS e Tailscale usando a mesma conta e a mesma base. A API testa a troca com duas origens isoladas.
- Conferir as telas do portal nos temas claro e escuro do sistema, em computador e celular. Testar pelo teclado os seletores de conexão, limpar a busca e abrir e fechar formulários, devolvendo o foco à ação original.

## How to get to it (user POV)

Quando o Manager web tiver sido compilado com `VITE_PORTAL_URL`, abra **Opções da conta → Portal da nuvem**. Confira se o navegador abre uma nova aba na origem configurada e mantém o painel anterior aberto. Sem essa configuração, acesse a origem exclusiva do portal diretamente. Entre na conta de teste do macOS. Confira o nome e a patente no rodapé da barra lateral. A primeira tela é Sincronização.

## Compilação da prévia conjunta

Com as dependências instaladas em `frontend`, execute `npm exec -- tsc -p portal/tsconfig.json --noEmit` e `npm exec -- vite build portal --outDir ../../debug/portal/site`. O serviço `backend.nuvem.app:servidor` deve receber o caminho absoluto dessa saída em `NUVEM_SITE` e a sua origem em `NUVEM_ORIGEM`. No build do Manager, defina `VITE_PORTAL_URL` com a mesma origem. Use HTTPS ou, apenas em teste local, HTTP em `localhost` ou `127.0.0.1`. A URL deve conter só a origem, sem dados de acesso, parâmetros ou caminhos.

O atalho não transfere a sessão do Manager. Confira que, sem uma sessão anterior do portal, a nova aba mostra o login do cliente. Ao sair do portal o painel original continua autenticado. O atalho fica oculto nos builds sem uma origem válida.

## Driving it with verificar.py and Playwright

Rode `python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py portal-nuvem` com `NUVEM_ORIGEM` local e `NUVEM_PROVAS` apontando para uma nova pasta de evidências na worktree. Para testar a troca, defina também `NUVEM_OUTRA` com a segunda origem local ativa, na mesma base de teste e com `NUVEM_VIA=tailscale`. A jornada executa o Chromium de teste e confere o nome e a patente antes de alterar os dados e confirma que o painel não oferece controles administrativos. Mantém capturas, árvores de acessibilidade e resultado. Testes de regras em `python -m pytest backend/nuvem/test_nuvem.py`.

## Gotchas

A jornada é independente de `provar` porque usa `backend.nuvem.app:servidor`, com chave, base e login próprios. A conta Pro precisa estar provisionada em uma base exclusiva a partir do arquivo privado local. Nunca use o banco do Manager. A verificação com a VPS, DNS, HTTPS e a política do Tailscale segue `implantacao/portal/GUIA.md`.
