# Teste dos dois Macs pela VPS: instalação de uso e saída da IA

Continuação do [roteiro do teste](teste-dois-macs-pela-vps.md), depois do passo 8 (limpeza do teste). Valem as mesmas variáveis (`R`, `REPO`, `MAC1`, `MAC2`, `CHAVE`, `P1`, `P2`), o `ssh2` com registro e o `api` de lá. Os passos 0 a 8 citados aqui são os daquele roteiro.

## Passo 9. Instalação de uso nos dois Macs

Depois do teste e da limpeza, os dois Macs ficam com o Manager de uso, a licença do dono e o compartilhamento ligado, para o dono e o sócio usarem ao mesmo tempo. Decisão do dono de 09/12: os perfis que os dois Macs têm hoje são de teste, então o Manager antigo e esses perfis são apagados, sem guardar, e o compartilhamento começa do zero. Regras desta fase:

- Antes de apagar, o inventário de cada Mac (versão do app, quantos perfis) vai para o relatório.
- Sai o Manager antigo: o app, a pasta de dados (`~/Library/Application Support/CloakBrowser Manager`) e o cache da janela do app (`~/Library/{Caches,WebKit,HTTPStorages}/dev.cloakbrowser.manager`). O `~/.cloakbrowser` fica: é o navegador e a licença, não o Manager nem os perfis (no Mac 1, a licença do passo 2 sai dele).
- O mesmo `.dmg` do teste (SHA-256 conferido), em `/Applications`.
- A licença é a do dono, a mesma nos dois Macs (vale para dois Macs; ver o relatório da licença), pela API, sem imprimir.

Os itens 1 a 4 valem para os dois Macs: no Mac 1 com `ssh $MAC1`, no Mac 2 com `ssh2`, e `N` é 1 ou 2.

1. Inventário: `bash -s < $REPO/scripts/dois_macs/retrato.sh > $R/inventario-N.txt`, mais `du -sh "$HOME/Library/Application Support/CloakBrowser Manager" "$HOME/.cloakbrowser" 2>/dev/null; pgrep -fl "CloakBrowser Manage[r]"`. O inventário mostra a versão do app (ou "não existe"), quantos perfis de uso há, se há ponteiro para outra pasta de dados e o `~/.cloakbrowser`. Copie versão e número de perfis para o relatório.
   - Passou se nenhum Manager está aberto. Se houver ponteiro para outra pasta de dados, ou mais de um app, pare e mande o inventário ao dono antes de apagar: a decisão dele cobre a pasta normal, não outra.
2. Apagar o Manager antigo:

```bash
rm -rf \
  "/Applications/CloakBrowser Manager.app" \
  "$HOME/Applications/CloakBrowser Manager.app" \
  "$HOME/Library/Application Support/CloakBrowser Manager" \
  "$HOME/Library/Caches/dev.cloakbrowser.manager" \
  "$HOME/Library/WebKit/dev.cloakbrowser.manager" \
  "$HOME/Library/HTTPStorages/dev.cloakbrowser.manager"
```

   - Passou se o retrato de novo dá "não existe" para os apps, os dados de uso e as pastas `Caches`, `WebKit` e `HTTPStorages` do app por id; `Preferences` e `Saved Application State` ficam como no inventário (não são apagados), e o `~/.cloakbrowser` com o mesmo resumo do inventário.
   - Se o `rm` do app em `/Applications` der "Permission denied" (usuário sem administrador), pare e peça, pelo dono, para arrastar o app antigo para o Lixo.
   - O item do chaveiro "chave da IA" do Manager antigo, se o retrato der "TEM", fica; anote para o dono.
3. Instalar o `.dmg`, em cada Mac: `scp` para `/tmp/cb-uso.dmg` (no Mac 2, anotado no registro), `shasum -a 256` igual ao do passo 1, e `'hdiutil attach -nobrowse -readonly -mountpoint /tmp/cb-dmg /tmp/cb-uso.dmg && ditto "/tmp/cb-dmg/CloakBrowser Manager.app" "/Applications/CloakBrowser Manager.app" && hdiutil detach /tmp/cb-dmg && rm /tmp/cb-uso.dmg && open "/Applications/CloakBrowser Manager.app"'`. Sem `--env`: ele usa a pasta de dados normal, vazia. Abra um túnel para a 8080 de cada Mac (`$P1` para o Mac 1, `$P2` para o Mac 2), como no passo 2.
   - Passou se a versão (`CFBundleShortVersionString`) é a do passo 1 e, pelo túnel, `GET /api/settings` mostra a pasta `~/Library/Application Support/CloakBrowser Manager`.
4. Licença do dono no Manager novo, como no passo 2, item 3, nos dois túneis. Passou se `GET /api/status` dá Pro e a versão do navegador do Mac 1.
5. Servidor: o passo 8 o deixou vazio; crie de novo as pastas comuns (passo 0, item 4). Entrar no compartilhamento como no passo 3: primeiro o Mac 1 (ele vira o "primeiro" e cria a senha do restic de uso), depois o Mac 2, com o nome que o dono escolher para o Mac do sócio. Versão combinada pelo Mac 1.
   - Passou se `testar-conexao` dá "ok" e `entrada/concluir` dá a entrada concluída nos dois, e o Mac 2 junta a senha sem "senha diferente".
6. Uso ao mesmo tempo, com os dois Managers de uso abertos:
   - Criar `uso-junto-<data>-a` no Mac 2 e `uso-junto-<data>-b` no Mac 1; `POST /api/catalogo/conferir` no outro. Passou se cada um aparece no outro Mac.
   - Abrir `-a` no Mac 2 e `-b` no Mac 1 ao mesmo tempo. Passou se os dois dão 200: perfis diferentes abrem juntos, sem conflito de trava.
   - Com `-a` aberto no Mac 2, abrir `-a` no Mac 1. Passou se 409 "em uso por <Mac do sócio>". Fechar os dois, esperar o envio e abrir `-a` no Mac 1. Passou se 200.
   - Fechar e arquivar os dois perfis da prova num Mac só (passo 8, item 1).
7. Deixe o Manager novo aberto nos dois Macs e feche só os túneis.

## Passo 10. Saída da IA

O Tailscale e o compartilhamento de perfis ficam; sai só o acesso da IA ao Mac do sócio.

1. Fechar os túneis (passo 8, item 2) e tirar a chave da VPS do `authorized_keys` do sócio (só a linha marcada `cb-teste-dois-macs`; as outras linhas dele ficam): `bash $REPO/scripts/dois_macs/chave_do_socio.sh tirar --alvo "$MAC2"`. Passou se "OK: a chave do teste saiu e não entra mais". Depois `shred -u $CHAVE ${CHAVE}.pub`.
2. Tirar da política a regra que deixa a VPS alcançar o Mac do sócio, gravando a fase `depois`, no PC do dono como no passo 0:

```bash
python -m scripts.dois_macs.politica provar --fase depois --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env
python -m scripts.dois_macs.politica aplicar --fase depois --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env --backup ~/.local/share/cb-dois-macs/backup
```

   - Passou se o `provar` dá todas as linhas OK e o `aplicar` diz "gravada: política da fase depois". Depois, na VPS, `nc -z -w 5 <IP do Mac do sócio> 22` falha e o Mac do sócio sai do `tailscale status` da VPS.
3. Na VPS, guarde no relatório o `$R/registro-mac2.txt`, os retratos e o inventário, e apague `$R`.
4. Avise o dono que acabou, para ele mandar ao sócio o "Depois" do texto dele (desligar o Login Remoto, se ele não usa para mais nada; abrir o Manager novo e conferir). Não há usuário para apagar.

## O que fica depois

- Nos dois Macs: o Manager do `.dmg` do teste em `/Applications`, com a licença do dono e o compartilhamento ligado. O Manager antigo e os perfis de teste foram apagados.
- A política da fase `depois`: os Macs do dono e do sócio alcançam do outro lado só a porta 22 do servidor dos perfis, e só como a conta `perfis` (SFTP, sem terminal). A VPS não alcança mais o Mac do sócio; o sócio não vê nenhum outro aparelho do dono.
- Cada Mac vê os perfis que o outro cria, pelo Manager, e a trava impede abrir o mesmo perfil nos dois ao mesmo tempo.

## Resultado a preencher

Instalação de uso: inventário no relatório, Mac 1 ( ) e Mac 2 ( ), Manager antigo apagado ( ), app novo e versão nos dois ( ), licença Pro ( ), compartilhamento nos dois ( ), perfil de um aparece no outro ( ), dois perfis abertos juntos ( ), mesmo perfil recusado ( ).

Saída da IA: chave fora do `authorized_keys` do sócio ( ), política `depois` gravada ( ), registro guardado ( ), sócio avisado ( ).
