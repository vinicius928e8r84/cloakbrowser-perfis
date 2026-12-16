# Portal web de sincronização

O site da nuvem mantém os perfis, grupos, versões, dispositivos e planos em um serviço próprio com autenticação central. A compilação em `frontend/portal` não envolve o Manager.

## Sub-features

- Criar grupo, cadastrar perfis, editar, reservar e restaurar versões.
- Acompanhar armazenamento, sessões, validade e sincronização.
- Login único de cliente e ausência de painel administrativo. A manutenção da VPS é externa ao portal.
- Em Meu perfil, alternar entre Servidor e Tailscale usando a mesma conta, com a mesma base. No teste local, a segunda origem apenas simula a rede privada.
- Conferir as telas do portal nos temas claro e escuro do sistema, em computador e celular. Testar pelo teclado os seletores de conexão, limpar a busca e abrir e fechar formulários, devolvendo o foco à ação original.

## How to get to it (user POV)

Abra a origem exclusiva do portal e entre na conta de teste do macOS. Confira o nome e a patente no rodapé da barra lateral. A primeira tela é Sincronização.

## Driving it with verificar.py and Playwright

Rode `python .agents/skills/verify-cloakbrowser-manager/scripts/verificar.py portal-nuvem` com `NUVEM_ORIGEM` local e `NUVEM_PROVAS` apontando para uma nova pasta de evidências na worktree. Para testar a troca, defina também `NUVEM_OUTRA` com a segunda origem local ativa, na mesma base de teste e com `NUVEM_VIA=tailscale`. A jornada executa o Chromium de teste e confere o nome e a patente antes de alterar os dados e confirma que o painel não oferece controles administrativos. Mantém capturas, árvores de acessibilidade e resultado. Testes de regras em `python -m pytest backend/nuvem/test_nuvem.py`.

## Gotchas

A jornada é independente de `provar` porque usa `backend.nuvem.app:servidor`, com chave, base e login próprios. A conta Pro precisa estar provisionada em uma base exclusiva a partir do arquivo privado local. Nunca use o banco do Manager. A verificação com a VPS, DNS, HTTPS e a política do Tailscale segue `implantacao/portal/GUIA.md`.
