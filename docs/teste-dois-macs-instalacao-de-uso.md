# Teste dos dois Macs pela VPS: instalação de uso e saída da IA

Continuação do [roteiro do teste](teste-dois-macs-pela-vps.md), depois do passo 8 (limpeza do teste). Valem as mesmas variáveis (`R`, `REPO`, `MAC1`, `MAC2`, `CHAVE`, `P1`, `P2`), o `ssh2` com registro e o `api` de lá. Os passos 0 a 8 citados aqui são os daquele roteiro.

## Passo 9. Instalação de uso no Mac do sócio

Depois do teste e da limpeza, o Mac do sócio fica com o Manager de uso, a licença do dono e o compartilhamento ligado, para o dono e o sócio usarem ao mesmo tempo. Nesta fase muda o Manager de uso do sócio. Regras dela:

- Nada é apagado: o app e os dados antigos vão para `~/cb-antigo-<data>`. O dono decide apagar depois que o sócio confirmar que não perdeu nada.
- O mesmo `.dmg` do teste (SHA-256 conferido), em `/Applications`.
- A licença é a do dono, a mesma do Mac 1 (vale para dois Macs; ver o relatório da licença), pela API, sem imprimir.
- No Mac 1, o dono decide antes se o Manager de uso dele entra no compartilhamento com os perfis que já tem. Ao concluir a entrada, o Manager sobe todos os perfis não arquivados ao servidor, e o sócio passa a vê-los. Sem essa resposta, não ligue o compartilhamento no Mac 1.

1. Inventário: `ssh2 'bash -s' < $REPO/scripts/dois_macs/retrato.sh > $R/inventario-2.txt`, mais `ssh2 'du -sh "$HOME/Library/Application Support/CloakBrowser Manager" "$HOME/.cloakbrowser" 2>/dev/null; pgrep -fl "CloakBrowser Manager"'`. O inventário mostra a versão do app (ou "não existe"), quantos perfis de uso há, se há ponteiro para outra pasta de dados e o `~/.cloakbrowser`.
   - Passou se nenhum Manager está aberto. Se houver ponteiro para outra pasta de dados, ou mais de um app, pare e mande o inventário ao dono antes de mover.
2. Guardar o antigo, sem apagar:

```bash
ssh2 'set -e; A="$HOME/cb-antigo-$(date +%Y%m%d)"; mkdir "$A"
  for o in "/Applications/CloakBrowser Manager.app" "$HOME/Applications/CloakBrowser Manager.app"; do
    if [ -e "$o" ]; then mv "$o" "$A/app-$(basename "$(dirname "$o")").app"; fi
  done
  if [ -e "$HOME/Library/Application Support/CloakBrowser Manager" ]; then mv "$HOME/Library/Application Support/CloakBrowser Manager" "$A/dados"; fi
  if [ -e "$HOME/.cloakbrowser" ]; then mv "$HOME/.cloakbrowser" "$A/cloakbrowser"; fi
  for o in Caches WebKit HTTPStorages; do
    if [ -e "$HOME/Library/$o/dev.cloakbrowser.manager" ]; then mv "$HOME/Library/$o/dev.cloakbrowser.manager" "$A/$o"; fi
  done
  ls -la "$A"'
```

   - Passou se `ls` mostra o que o inventário tinha, e o retrato de novo dá "não existe" para app, dados e `~/.cloakbrowser`. O cache da janela vai junto para o app novo não mostrar telas velhas.
   - Se o `mv` do app em `/Applications` der "Permission denied" (o sócio não é administrador), pare e peça ao sócio, pelo dono, para arrastar o app antigo para `~/cb-antigo-<data>`.
   - Itens do chaveiro do Manager antigo ("chave da IA", se o retrato der "TEM") ficam; anote para o dono.
3. Instalar o `.dmg`: `scp` para `/tmp/cb-uso.dmg` (anotado no registro), `shasum -a 256` igual ao do passo 1, e `ssh2 'hdiutil attach -nobrowse -readonly -mountpoint /tmp/cb-dmg /tmp/cb-uso.dmg && ditto "/tmp/cb-dmg/CloakBrowser Manager.app" "/Applications/CloakBrowser Manager.app" && hdiutil detach /tmp/cb-dmg && rm /tmp/cb-uso.dmg && open "/Applications/CloakBrowser Manager.app"'`. Sem `--env`: ele usa a pasta de dados normal, vazia.
   - Passou se a versão (`CFBundleShortVersionString`) é a do passo 1 e, pelo túnel `$P2`, `GET /api/settings` mostra a pasta `~/Library/Application Support/CloakBrowser Manager`.
4. Licença do dono no Manager novo, como no passo 2, item 3, só com `$P2`. Passou se `GET /api/status` dá Pro e a versão do navegador do Mac 1.
5. Servidor: o passo 8 o deixou vazio; crie de novo as pastas comuns (passo 0, item 4). Entrar no compartilhamento como no passo 3: primeiro o Mac 1 com o Manager de uso dele (se o dono aprovou; ele vira o "primeiro" e cria a senha do restic de uso), depois o Mac 2, com o nome que o dono escolher para o Mac do sócio. Versão combinada pelo Mac 1.
   - Passou se `testar-conexao` dá "ok" e `entrada/concluir` dá a entrada concluída nos dois, e o Mac 2 junta a senha sem "senha diferente".
6. Uso ao mesmo tempo, com os dois Managers de uso abertos:
   - Criar `uso-junto-<data>-a` no Mac 2 e `uso-junto-<data>-b` no Mac 1; `POST /api/catalogo/conferir` no outro. Passou se cada um aparece no outro Mac.
   - Abrir `-a` no Mac 2 e `-b` no Mac 1 ao mesmo tempo. Passou se os dois dão 200: perfis diferentes abrem juntos, sem conflito de trava.
   - Com `-a` aberto no Mac 2, abrir `-a` no Mac 1. Passou se 409 "em uso por <Mac do sócio>". Fechar os dois, esperar o envio e abrir `-a` no Mac 1. Passou se 200.
   - Fechar e arquivar os dois perfis da prova num Mac só (passo 8, item 1).
7. Deixe o Manager novo aberto no Mac do sócio e feche só o túnel.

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
4. Avise o dono que acabou, para ele mandar ao sócio o "Depois" do texto dele (desligar o Login Remoto, se ele não usa para mais nada; conferir o Manager novo; dizer se falta algo do antigo). Não há usuário para apagar.

## O que fica depois

- No Mac do sócio: o Manager do `.dmg` do teste em `/Applications`, com a licença do dono e o compartilhamento ligado; o app e os dados antigos em `~/cb-antigo-<data>`, até o dono decidir.
- A política da fase `depois`: os Macs do dono e do sócio alcançam do outro lado só a porta 22 do servidor dos perfis, e só como a conta `perfis` (SFTP, sem terminal). A VPS não alcança mais o Mac do sócio; o sócio não vê nenhum outro aparelho do dono.
- Cada Mac vê os perfis que o outro cria, pelo Manager, e a trava impede abrir o mesmo perfil nos dois ao mesmo tempo.

## Resultado a preencher

Instalação de uso: inventário mandado ao dono ( ), antigo em `~/cb-antigo-<data>` ( ), app novo e versão ( ), licença Pro ( ), compartilhamento nos dois ( ), perfil de um aparece no outro ( ), dois perfis abertos juntos ( ), mesmo perfil recusado ( ).

Saída da IA: chave fora do `authorized_keys` do sócio ( ), política `depois` gravada ( ), registro guardado ( ), sócio avisado ( ).
