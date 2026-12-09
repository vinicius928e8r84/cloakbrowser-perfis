# Teste dos dois Macs pela VPS

Roteiro que o agente roda sozinho, da VPS, no Mac do dono (Mac 1, alias `fm-mac` no `~/.ssh/config` da VPS) e no Mac do sócio (Mac 2, usuário de teste). É a versão automática do [teste de aceitação à mão](teste-de-aceitacao-dois-macs.md): os mesmos itens, pelo Manager instalado e pela API dele, sem ninguém clicar.

Os scripts ficam em `scripts/dois_macs/`:

| Script | Onde roda | Para quê |
| --- | --- | --- |
| `servidor_perfis.sh` | VPS, como root | refaz o servidor dos perfis: conta de arquivos só SFTP e um segundo `tailscaled`, etiquetado `tag:perfis` |
| `politica.py` | VPS ou PC do dono | gera, prova e grava a política do Tailscale de cada fase (`teste` e `depois`) |
| `chave_do_socio.sh` | VPS | imprime o comando que o sócio cola, confere a chave e a tira no fim |
| `conteudo_do_perfil.py` | VPS | mexe e confere o perfil de teste aberto, pelo CDP do Manager |

O passo a passo do sócio está em [teste-dois-macs-passos-do-socio.md](teste-dois-macs-passos-do-socio.md).

## Regras

- Só perfis de teste (`teste-dois-macs-1` e `teste-dois-macs-2`), numa pasta de dados só do teste em cada Mac. Nenhum perfil de uso é aberto, copiado ou mexido. A pasta de dados normal do Manager (`~/Library/Application Support/CloakBrowser Manager`) não muda.
- Nada de conta real: os sites são públicos e de teste.
- A licença Pro sai do arquivo do dono e vai pela API do Manager, sem aparecer na tela nem em log.
- Os dois Macs usam o mesmo `.dmg`, conferido pelo SHA-256.
- O acesso da VPS ao Mac do sócio é só para o teste. A limpeza tira a chave, a regra da política e (pelo sócio) o usuário de teste.

## Variáveis

Num shell da VPS, como `factory`:

```bash
R=~/cb-teste-dois-macs            # pasta do teste na VPS, fora do que o chief da VPS usa
REPO=$R/repo                      # clone do repositório no commit do teste
MAC1=fm-mac                       # alias do Mac do dono
MAC2=teste-cb@<IP do Mac do sócio na rede privada>
CHAVE=~/.ssh/id_ed25519_teste_socio
SERVIDOR=<IP do servidor dos perfis na rede privada>   # o perfis-vps
T='$HOME/cb-teste-dois-macs'      # pasta do teste dentro de cada Mac (expandida lá)
P1=18081; P2=18082                # portas locais dos túneis até o Manager de cada Mac
ssh2() { ssh -F /dev/null -i "$CHAVE" -o IdentitiesOnly=yes -o BatchMode=yes "$MAC2" "$@"; }
api() { curl -s -m 600 -w '\n%{http_code}\n' -H 'Content-Type: application/json' "$@"; }
```

`IP do Mac do sócio`: `tailscale status | grep socio` na VPS. O usuário de teste é o que o comando do sócio mostrou em "Pronto: a chave do teste está no usuário ...".

## Passo 0. Acesso e pré-requisitos

1. `bash $REPO/scripts/dois_macs/chave_do_socio.sh conferir --alvo "$MAC2"` e `ssh $MAC1 true`.
   - Passou se aparece "OK: a chave do teste entra como <usuário de teste>", "OK: a chave não repassa outra porta além da 8080" e "OK: a chave recusa o repasse reverso (-R)".
2. Política na fase de teste, no PC do dono, onde estão a chave da API e a configuração (`ssh windows-pc` da VPS), numa cópia do repositório: `python -m scripts.dois_macs.politica provar --fase teste --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env`. Passou se todas as linhas são OK. A chave da API não sai do PC.
3. Em cada Mac (`ssh $MAC1 ...` e `ssh2 ...`): `sw_vers -productVersion; uname -m; lsof -nP -iTCP:8080 -sTCP:LISTEN`.
   - Passou se o macOS é 13 ou mais novo (o `open --env` do passo 2 precisa) e nada escuta na 8080. Se o Manager de uso do dono estiver aberto no Mac 1, pare e peça ao dono para fechá-lo; não feche por ele.
4. Servidor vazio: `ssh root@<vps> 'ls -A /srv/perfis'`. Anote o que há. Passou se está vazio; se não estiver, pare e pergunte ao chief (pode ser dado de verdade).
5. Senha do restic no chaveiro de cada Mac: `security find-generic-password -s "CloakBrowser Manager: senha do restic" >/dev/null 2>&1 && echo TEM || echo sem` (no Mac 1 e no Mac 2).
   - Passou se "sem" nos dois. O item é um só por usuário do macOS, não por pasta de dados: se ele existir, o Manager do teste reusaria a senha de verdade e a limpeza a apagaria. Se aparecer "TEM", pare e pergunte ao chief; não siga nem apague.
6. App do teste fora das pastas do dono: ele vai para `$T/app` em cada Mac (passo 1). Confira só que `ls "$T"` falha nos dois (a pasta do teste ainda não existe). Se existir, pare e pergunte.
7. Playwright só o cliente, sem navegador: `python3 -m venv $R/venv && $R/venv/bin/pip install playwright==<a versão de backend/requirements.txt>`.

## Passo 1. A mesma versão do Manager nos dois Macs

1. O `.dmg`: o do release do commit combinado com o dono, ou o do workflow `Release` rodado à mão (`gh workflow run release.yml --ref main`, depois `gh run download <id> -n macos-universal-dmg -D $R/dmg`).
2. `sha256sum $R/dmg/*.dmg`, copie para cada Mac (`scp $R/dmg/*.dmg $MAC1:/tmp/cb-teste.dmg` e o mesmo com `scp -F /dev/null -i $CHAVE` para o Mac 2) e confira `shasum -a 256 /tmp/cb-teste.dmg` em cada um.
3. Em cada Mac, numa pasta só do teste (nada vai para `/Applications` nem para `~/Applications`, então o app do dono não é trocado): `hdiutil attach -nobrowse -readonly -mountpoint /tmp/cb-dmg /tmp/cb-teste.dmg && mkdir -p "$T/app" && ditto "/tmp/cb-dmg/CloakBrowser Manager.app" "$T/app/CloakBrowser Manager.app" && hdiutil detach /tmp/cb-dmg && rm /tmp/cb-teste.dmg`.
   - Passou se `defaults read "$T/app/CloakBrowser Manager.app/Contents/Info.plist" CFBundleShortVersionString` é igual nos dois.

## Passo 2. Abrir o Manager do teste e pôr a licença

1. Em cada Mac, com a pasta de dados do teste:

```bash
mkdir -p "$T/dados" && open -n --env CLOAKBROWSER_MANAGER_DATA_DIR="$T/dados" "$T/app/CloakBrowser Manager.app"
```

2. Túneis da VPS até o Manager: `ssh -f -N -L $P1:127.0.0.1:8080 $MAC1` e `ssh -F /dev/null -i $CHAVE -o IdentitiesOnly=yes -f -N -L $P2:127.0.0.1:8080 $MAC2`. Espere `curl -s http://127.0.0.1:$P1/api/status` e o mesmo na `$P2` responderem.
   - Passou se `curl -s http://127.0.0.1:$P1/api/settings` mostra a pasta `.../cb-teste-dois-macs/dados` (não a pasta normal). Se mostrar a normal, pare: `POST /api/shutdown` e confira o `open --env`.
3. Licença Pro, sem imprimir (o arquivo do dono fica no Mac 1):

```bash
for P in $P1 $P2; do
  ssh $MAC1 'cat ~/.cloakbrowser/license.key' \
    | python3 -c 'import json,sys; print(json.dumps({"license_key": sys.stdin.read().strip()}))' \
    | curl -s -o /dev/null -w '%{http_code}\n' -X PUT -H 'Content-Type: application/json' -d @- http://127.0.0.1:$P/api/settings
done
```

   - Passou se os dois dão `200` e `curl -s http://127.0.0.1:$P/api/status` mostra o plano Pro e a mesma versão do navegador nos dois.
4. Chave fixa de senhas e cookies, em cada Mac: `security find-generic-password -s "Chromium Safe Storage" >/dev/null 2>&1 && echo TEM || echo sem`. Passou se "sem".

## Passo 3. Entrar no compartilhamento

Primeiro no Mac 1, depois no Mac 2 (o segundo junta a senha do restic que o primeiro criou):

```bash
api -X PUT -d '{"nome": "Mac do dono (teste)"}' http://127.0.0.1:$P1/api/entrada/nome
api -X PUT -d "{\"endereco\": \"$SERVIDOR\", \"conta\": \"perfis\"}" http://127.0.0.1:$P1/api/servidor
api -X POST http://127.0.0.1:$P1/api/servidor/testar-conexao
api -X PUT -d '{"ligado": true}' http://127.0.0.1:$P1/api/compartilhamento
api -X POST http://127.0.0.1:$P1/api/entrada/senha
api -X POST http://127.0.0.1:$P1/api/entrada/concluir
```

No Mac 2, o mesmo com `$P2` e o nome "Mac do sócio (teste)".

- Passou se `testar-conexao` dá `"estado": "ok"` nos dois, `entrada/senha` dá 200 nos dois (no Mac 2, sem "senha diferente") e `GET /api/entrada` mostra a entrada concluída.
- Versão do navegador combinada: `api -X POST -d '{"confirmar": true}' http://127.0.0.1:$P1/api/versao-combinada/combinar` e `GET /api/versao-combinada` igual nos dois.

## Passo 4. Perfil do Mac 1: aberto no Mac 1, recusado no Mac 2

1. Extensão de teste em cada Mac: `$R/venv/bin/python -m scripts.dois_macs.conteudo_do_perfil extensao $R/ext` e copie `$R/ext` para `$T/ext` nos dois (`scp -r`).
2. No Mac 1: `api -X POST -d "{\"name\": \"teste-dois-macs-1\", \"extension_folders\": [\"<\$T expandido>/ext\"]}" http://127.0.0.1:$P1/api/profiles`. Anote o `id` como `ID1`.
3. Abrir no Mac 1: `api -X POST http://127.0.0.1:$P1/api/profiles/$ID1/launch`. Passou se 200.
4. Semear: `$R/venv/bin/python -m scripts.dois_macs.conteudo_do_perfil semear --cdp http://127.0.0.1:$P1/api/profiles/$ID1/cdp > $R/antes-1.json`.
   - Passou se sai com 0 (cookie, senha, histórico e contador em 3). Guarde `$R/antes-1.json`: tem a impressão digital do Mac 1.
5. Com o perfil aberto no Mac 1, no Mac 2: `api -X POST http://127.0.0.1:$P2/api/catalogo/conferir` e `GET /api/profiles`.
   - Passou se `teste-dois-macs-1` aparece no Mac 2 sem cópia à mão.
6. Tentar abrir no Mac 2: `api -X POST http://127.0.0.1:$P2/api/profiles/$ID1/launch`.
   - Passou se a resposta é `409` com "Este perfil está em uso por Mac do dono (teste), desde ..." e `GET /api/profiles/$ID1/uso` no Mac 2 mostra a trava do Mac 1.

## Passo 5. O perfil do Mac 1 abre no Mac 2 igual

1. Fechar no Mac 1: `api -X POST http://127.0.0.1:$P1/api/profiles/$ID1/stop`. Espere `GET /api/emprestimo` no Mac 1 sem envio pendente e a trava sumir (`GET /api/servidor/perfis/$ID1/trava` com `"trava": null`).
2. Abrir no Mac 2 e cronometrar: `time api -X POST http://127.0.0.1:$P2/api/profiles/$ID1/launch`. Passou se 200; anote o tempo.
3. Conferir: `$R/venv/bin/python -m scripts.dois_macs.conteudo_do_perfil conferir --cdp http://127.0.0.1:$P2/api/profiles/$ID1/cdp --antes $R/antes-1.json`.
   - Passou se todas as linhas são OK: três abas, cookie com validade, login só com cookie de sessão, senha salva, histórico, extensão com o contador em 4 e impressão digital igual (agente, plataforma, idiomas, fuso, núcleos, tela, GPU e canvas).
4. Rode de novo o item 4 do passo 2 no Mac 2.
5. Agora o contrário da trava: com o perfil aberto no Mac 2, `api -X POST http://127.0.0.1:$P1/api/profiles/$ID1/launch`. Passou se `409` com "em uso por Mac do sócio (teste)".
6. Fechar no Mac 2 e esperar o envio, como no item 1.

## Passo 6. Perfil do Mac 2 abre no Mac 1

Os passos 4 e 5 trocando os Macs: o perfil `teste-dois-macs-2` nasce no Mac 2 (`$P2`), é semeado lá (`$R/antes-2.json`), é recusado no Mac 1 enquanto aberto no Mac 2, e depois abre e é conferido no Mac 1.

- Passou nas mesmas condições dos passos 4 e 5.

## Passo 7. Ninguém no mesmo perfil ao mesmo tempo

Com `teste-dois-macs-1` fechado nos dois, peça a abertura nos dois ao mesmo tempo:

```bash
api -X POST http://127.0.0.1:$P1/api/profiles/$ID1/launch > $R/corrida-1.txt &
api -X POST http://127.0.0.1:$P2/api/profiles/$ID1/launch > $R/corrida-2.txt &
wait; tail -n1 $R/corrida-*.txt
```

- Passou se um dá `200` e o outro `409` com o aviso de "em uso". Nunca os dois `200`. Feche o que abriu e espere o envio.
- Repita três vezes.

## Passo 8. Limpeza

Na ordem. Cada item diz como conferir.

1. Fechar tudo e apagar os perfis de teste: em cada Mac, `POST /api/profiles/<id>/stop` no que estiver aberto, esperar o envio, e `POST /api/profiles/<id>/archive` nos dois perfis de teste. Depois `api -X POST http://127.0.0.1:$P/api/shutdown` nos dois e feche os túneis (`pkill -f "L $P1:127.0.0.1:8080"`, o mesmo com `$P2`).
2. Servidor: os dados do teste saem todos, porque o servidor estava vazio no passo 0: `ssh root@<vps> 'find /srv/perfis -mindepth 1 -delete && ls -A /srv/perfis'`. Passou se não lista nada.
3. Mac 1: `rm -rf "$T"` (leva o app e os dados do teste) e, como o passo 0 deu "sem" (o item foi criado pelo teste), `security delete-generic-password -s "CloakBrowser Manager: senha do restic"`. Se o passo 0 tivesse dado "TEM", o teste não teria seguido; nunca apague um item que já existia. Passou se `ls -d ~/cb-teste-dois-macs` falha, `security find-generic-password -s "CloakBrowser Manager: senha do restic"` não acha nada e `~/Library/Application Support/CloakBrowser Manager` não mudou. Se o `security` reclamar de chaveiro trancado, peça ao dono para apagar o item "CloakBrowser Manager: senha do restic" no app Acesso às Chaves.
4. Mac 2: `ssh2 'rm -rf "$HOME/cb-teste-dois-macs"'` (o usuário de teste inteiro sai no item 7).
5. Tirar a chave da VPS do Mac do sócio: `bash $REPO/scripts/dois_macs/chave_do_socio.sh tirar --alvo "$MAC2"`. Passou se "OK: a chave do teste saiu e não entra mais". Depois `shred -u $CHAVE ${CHAVE}.pub`.
6. Tirar da política a regra que deixa a VPS alcançar o Mac do sócio, gravando a fase `depois`, no PC do dono como no passo 0:

```bash
python -m scripts.dois_macs.politica provar --fase depois --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env
python -m scripts.dois_macs.politica aplicar --fase depois --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env --backup ~/.local/share/cb-dois-macs/backup
```

   - Passou se o `provar` dá todas as linhas OK e o `aplicar` diz "gravada: política da fase depois". Depois, na VPS, `nc -z -w 5 <IP do Mac do sócio> 22` falha e o Mac do sócio sai do `tailscale status` da VPS.
7. O sócio apaga o usuário de teste (passo "Depois do teste" do texto dele). Peça ao dono para mandar a mensagem e confirme com o sócio.

## O que fica depois do teste

- A política da fase `depois`: os Macs do dono e do sócio alcançam do outro lado só a porta 22 do servidor dos perfis, e só como a conta `perfis` (SFTP, sem terminal). A VPS não alcança mais o Mac do sócio; o sócio não vê nenhum outro aparelho do dono.
- Cada Mac vê os perfis que o outro cria, pelo Manager, e a trava impede abrir o mesmo perfil nos dois ao mesmo tempo.
- O servidor dos perfis vazio, pronto para os perfis de uso, quando o dono decidir ligar o compartilhamento.

## Resultado a preencher

| Item | Mac 1 → Mac 2 | Mac 2 → Mac 1 |
| --- | --- | --- |
| Recusado com aviso enquanto aberto no outro | | |
| Abas, cookie, login, senha, histórico, extensão | | |
| Impressão digital igual | | |
| Tempo para abrir no outro Mac (s) | | |
| Corrida: um 200 e um 409, três vezes | | |
| Chave fixa (sem "Chromium Safe Storage") | | |

Limpeza: perfis arquivados ( ), servidor vazio ( ), pasta e chaveiro do Mac 1 ( ), chave da VPS fora ( ), política `depois` gravada ( ), usuário de teste apagado pelo sócio ( ).
