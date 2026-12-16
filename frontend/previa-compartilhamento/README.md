# Compartilhamento no site de teste

Esta prévia substitui a seção **Configurações → Software** somente na compilação de teste. O painel padrão e o pacote instalado continuam com o componente original. O site usa o login do Manager e as sessões da conta de teste. A sincronização, a cota, as versões, os backups e as atualizações são simulados. Nenhum botão da prévia configura a rede ou instala software.

## Como testar

Em uma worktree separada, com o ambiente Python do Manager, o Playwright com Chromium e as dependências de `frontend` disponíveis, rode na raiz do projeto

```sh
(cd frontend && node_modules/.bin/tsc -p previa-compartilhamento && node_modules/.bin/vite build --config previa-compartilhamento/vite.config.ts)
python .agents/skills/verify-cloakbrowser-manager/scripts/previa_compartilhamento.py --porta 19324
```

Use uma porta livre e inédita. A compilação fica em `.plans/web-compartilhamento`. O servidor escuta apenas na interface local. Cada execução usa uma pasta privada nova em `~/.config/clocap/testes/execucoes`, com dados, cookie de sessão e chaveiro próprios. A única conta provisionada vem da entrada do sistema em `~/.config/clocap/testes/contas.json`. Se a conta estiver indisponível, a validação fica pendente.

1. Abra o endereço local do processo numa sessão separada e entre com a conta de teste do sistema. Confirme o nome e a patente **Usuário Pro**.
2. Abra **Configurações → Software**. Para a conta Pro, confira que aparecem Este Mac, Sistema e Armazenamento. Em Sistema, ligue a chave, clique em Baixar e reinstalar e acompanhe as etapas simuladas. Confira os dois temas nas larguras de computador e celular.
3. Na visão Admin dos testes de componentes, abra **Ver sessões** pelo teclado. Confira **Este navegador**, feche com Esc e verifique a volta do foco. Dois navegadores no mesmo computador contam como duas sessões.
4. Na visão Admin dos testes de componentes, alterne sincronização e atualização de forma independente. Os interruptores guardam a preferência na aba por conta. **Conferir agora** simula uma verificação.
5. Confirme que o Pro não vê a administração do servidor. Exercite o Admin apenas com os testes de componentes, sem entrar na conta pessoal. O servidor da prévia reserva os dados administrativos para o papel interno `fundador`. O papel `admin` representa o Usuário Pro.

Encerre apenas o processo desta prévia com Ctrl+C quando terminar.

## Testes automatizados

```sh
python -m unittest discover -s .agents/skills/verify-cloakbrowser-manager/scripts -p 'test_previa_compartilhamento.py'
(cd frontend && npm test -- previa-compartilhamento)
```
