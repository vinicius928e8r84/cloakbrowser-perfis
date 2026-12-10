# Teste dos dois Macs pela VPS

Roteiro que o agente roda sozinho, da VPS, no Mac do dono (Mac 1, alias `fm-mac` no `~/.ssh/config` da VPS) e no Mac do sócio (Mac 2, no usuário de sempre dele, decisão do dono de 09/12). É a versão automática do [teste de aceitação à mão](teste-de-aceitacao-dois-macs.md): os mesmos itens, pelo Manager instalado e pela API dele, sem ninguém clicar.

Três fases, nesta ordem: o teste com app e dados só do teste (passos 0 a 8), a instalação de uso no Mac do sócio, para o dono e o sócio usarem ao mesmo tempo (passo 9), e a saída da IA (passo 10).

Os scripts ficam em `scripts/dois_macs/`:

| Script | Onde roda | Para quê |
| --- | --- | --- |
| `servidor_perfis.sh` | VPS, como root | refaz o servidor dos perfis: conta de arquivos só SFTP e um segundo `tailscaled`, etiquetado `tag:perfis` |
| `politica.py` | VPS ou PC do dono | gera, prova e grava a política do Tailscale de cada fase (`teste` e `depois`) |
| `chave_do_socio.sh` | VPS | imprime o comando que o sócio cola, confere a chave e a tira no fim |
| `conteudo_do_perfil.py` | VPS | mexe e confere o perfil de teste aberto, pelo CDP do Manager |
| `retrato.sh` | cada Mac, pelo SSH | retrato do que o teste promete não mudar, para comparar antes e depois |

O passo a passo do sócio está em [teste-dois-macs-passos-do-socio.md](teste-dois-macs-passos-do-socio.md).

## Regras

- Só perfis de teste (`teste-dois-macs-1` e `teste-dois-macs-2`), numa pasta de dados só do teste em cada Mac. Nenhum perfil de uso é aberto, copiado ou mexido.
- Os dois Macs rodam o teste no usuário de sempre de cada um. Tudo do teste fica em `~/cb-teste-dois-macs` (app, dados, binário do navegador, extensão). Não mudam: a pasta de dados normal do Manager (`~/Library/Application Support/CloakBrowser Manager`), o app de uso (`/Applications`, `~/Applications`), o `~/.cloakbrowser` fora da subpasta `denials` (binário e licença de uso) e os itens do chaveiro que já existiam. O `retrato.sh` do passo 0 e o da limpeza provam isso.
- A subpasta `~/.cloakbrowser/denials` é a exceção: a biblioteca `cloakbrowser` 0.7.3 a cria a cada abertura de perfil, sempre no HOME (ignora o `CLOAKBROWSER_CACHE_DIR`). Ela grava ali só quando a licença é recusada e apaga dali os `.json` velhos. Se ela não existia antes, a limpeza a tira; se existia, a limpeza compara a listagem.
- O app do teste tem o mesmo id do app de uso (`dev.cloakbrowser.manager`), e o macOS guarda o cache da janela dele em `~/Library/Caches/dev.cloakbrowser.manager` e `~/Library/WebKit/dev.cloakbrowser.manager` (no ensaio, o app do teste criou as duas). Se não existiam antes, a limpeza as tira; se existiam, o app do teste usou o cache da janela do app de uso (só cache da interface; anote no resultado).
- O Manager do teste tem de ser aberto com `open` (passo 2), que o põe na sessão gráfica do usuário: pela sessão do SSH, o chaveiro recusa gravar ("User interaction is not allowed"). Apagar um item pelo SSH funciona (provado no ensaio).
- No Mac do sócio, todo comando passa pelo `ssh2`, que anota data e comando em `$R/registro-mac2.txt`; os `scp` e túneis para o Mac 2 vão anotados à mão no mesmo arquivo. O registro vai junto do relatório do teste.
- Fora de `~/cb-teste-dois-macs`, no Mac do sócio, o teste só toca a linha marcada `cb-teste-dois-macs` do `~/.ssh/authorized_keys`, os itens do chaveiro que o próprio teste criar, a subpasta `denials` e as duas pastas de cache do app por id. A instalação de uso (passo 9) é outra fase, com regras próprias.
- Nada de conta real: os sites são públicos e de teste.
- A licença Pro sai do arquivo do dono e vai pela API do Manager, sem aparecer na tela nem em log.
- Os dois Macs usam o mesmo `.dmg`, conferido pelo SHA-256.
- O acesso da VPS ao Mac do sócio é só para o teste e a instalação de uso. A limpeza (passo 8) tira a pasta `~/cb-teste-dois-macs`; a saída da IA (passo 10) tira a chave do `authorized_keys` dele e a regra da política.

## Variáveis

Num shell da VPS, como `factory`:

```bash
R=~/cb-teste-dois-macs            # pasta do teste na VPS, fora do que o chief da VPS usa
REPO=$R/repo                      # clone do repositório no commit do teste
MAC1=fm-mac                       # alias do Mac do dono
MAC2=<usuário do sócio>@<IP do Mac do sócio na rede privada>
CHAVE=~/.ssh/id_ed25519_teste_socio
SERVIDOR=<IP do servidor dos perfis na rede privada>   # o perfis-vps
T='$HOME/cb-teste-dois-macs'      # pasta do teste dentro de cada Mac (expandida lá)
P1=18081; P2=18082                # portas locais dos túneis até o Manager de cada Mac
ssh2() { printf '%s %s\n' "$(date -Is)" "$*" >> "$R/registro-mac2.txt"; ssh -F /dev/null -i "$CHAVE" -o IdentitiesOnly=yes -o BatchMode=yes "$MAC2" "$@"; }
api() { curl -s -m 600 -w '\n%{http_code}\n' -H 'Content-Type: application/json' "$@"; }
```

`IP do Mac do sócio`: `tailscale status | grep socio` na VPS. O usuário do sócio é o que o comando dele mostrou em "Pronto: a chave do teste está no usuário ...".

## Passo 0. Acesso e pré-requisitos

1. `bash $REPO/scripts/dois_macs/chave_do_socio.sh conferir --alvo "$MAC2"` e `ssh $MAC1 true`.
   - Passou se aparece "OK: a chave do teste entra como <usuário do sócio>", "OK: a chave não repassa outra porta além da 8080" e "OK: a chave recusa o repasse reverso (-R)".
2. Política na fase de teste, no PC do dono, onde estão a chave da API e a configuração (`ssh windows-pc` da VPS), numa cópia do repositório: `python -m scripts.dois_macs.politica provar --fase teste --config ~/.local/share/cb-dois-macs/config.env --chave-api ~/.config/tailscale-api.env`. Passou se todas as linhas são OK. A chave da API não sai do PC.
3. Em cada Mac (`ssh $MAC1 ...` e `ssh2 ...`): `sw_vers -productVersion; uname -m; lsof -nP -iTCP:8080 -sTCP:LISTEN`.
   - Passou se o macOS é 13 ou mais novo (o `open --env` do passo 2 precisa) e nada escuta na 8080. O Manager do teste usa a mesma porta do Manager de uso: se o de uso estiver aberto em algum dos Macs, pare e peça ao dono (para o Mac 2, ao dono pedir ao sócio) para fechá-lo; não feche por eles.
4. Servidor vazio: `ssh root@<vps> 'ls -A /srv/perfis'`. Anote o que há. Passou se está vazio; se não estiver, pare e pergunte ao chief (pode ser dado de verdade).
   - Depois, crie as pastas comuns como a conta `perfis`: `ssh root@<vps> 'cd /srv/perfis && for d in catalogo macs aquecimento aquecimento-tentativas; do runuser -u perfis -- mkdir -p "cloakbrowser/comum/$d"; done'`. Num servidor vazio, o Manager 3a4697d não cria essas pastas pelo SFTP (o `gravar` não cria a pasta de cima) e criar um perfil dá 502 "Não consegui enviar a mudança ao servidor" (achado no ensaio de 09/12). Contorno até o Manager ser consertado.
5. Retrato de cada Mac, antes de tudo: `ssh $MAC1 'bash -s' < $REPO/scripts/dois_macs/retrato.sh > $R/retrato-antes-1.txt` e `ssh2 'bash -s' < $REPO/scripts/dois_macs/retrato.sh > $R/retrato-antes-2.txt`. Ele lista o app e os dados de uso, o `~/.cloakbrowser` (com `denials` à parte), as pastas do app por id, o `authorized_keys` sem a linha do teste e os itens do chaveiro; dos arquivos, só quantos são e um resumo do conteúdo.
   - Passou se "chaveiro: sem CloakBrowser Manager: senha do restic" nos dois. O item é um só por usuário do macOS, não por pasta de dados: se ele existir, o Manager do teste reusaria a senha de verdade e a limpeza a apagaria. Se aparecer "TEM", pare e pergunte ao chief; não siga nem apague.
   - "Chromium Safe Storage": se der "TEM" num Mac (outro navegador Chromium o criou), o critério da chave fixa da #78 (passo 2, item 4) não dá para provar naquele Mac. Anote isso no resultado e siga; o dono decide se basta o outro Mac.
6. Pasta do teste: o app, os dados e o binário vão para `$T` em cada Mac. Passou se o retrato diz "pasta do teste ~/cb-teste-dois-macs: não existe" nos dois. Se existir, pare e pergunte.
7. Playwright só o cliente, sem navegador: `python3 -m venv $R/venv && $R/venv/bin/pip install playwright==<a versão de backend/requirements.txt>`.

## Passo 1. A mesma versão do Manager nos dois Macs

1. O `.dmg`: o do workflow `Release` que o dono rodou à mão na `main` para o teste (sem publicar), baixado com `gh run download <id do run> -R <dono>/cloakbrowser-perfis -n macos-universal-dmg -D $R/dmg`. Anote o SHA-256 no resultado.
2. `sha256sum $R/dmg/*.dmg`, copie para cada Mac (`scp $R/dmg/*.dmg $MAC1:/tmp/cb-teste.dmg` e o mesmo com `scp -F /dev/null -i $CHAVE` para o Mac 2) e confira `shasum -a 256 /tmp/cb-teste.dmg` em cada um.
3. Em cada Mac, numa pasta só do teste (nada vai para `/Applications` nem para `~/Applications`, então o app de uso não é trocado): `hdiutil attach -nobrowse -readonly -mountpoint /tmp/cb-dmg /tmp/cb-teste.dmg && mkdir -p "$T/app" && ditto "/tmp/cb-dmg/CloakBrowser Manager.app" "$T/app/CloakBrowser Manager.app" && hdiutil detach /tmp/cb-dmg && rm /tmp/cb-teste.dmg`.
   - Passou se `defaults read "$T/app/CloakBrowser Manager.app/Contents/Info.plist" CFBundleShortVersionString` é igual nos dois.

## Passo 2. Abrir o Manager do teste e pôr a licença

1. Em cada Mac, com a pasta de dados e a do binário só do teste (sempre com `open`, que abre na sessão gráfica; ver Regras):

```bash
mkdir -p "$T/dados" "$T/cache" && open -n --env CLOAKBROWSER_MANAGER_DATA_DIR="$T/dados" --env CLOAKBROWSER_CACHE_DIR="$T/cache" "$T/app/CloakBrowser Manager.app"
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
4. Chave fixa de senhas e cookies, em cada Mac, depois de abrir um perfil de teste: `security find-generic-password -s "Chromium Safe Storage" >/dev/null 2>&1 && echo TEM || echo sem`.
   - Com "sem" no `$R/retrato-antes-N.txt` daquele Mac: passou se continua "sem". Se der "TEM", a chave fixa falhou: anote a falha no resultado, guarde `echo TEM > $R/safe-storage-criado-N.txt` e siga; a limpeza apaga o item.
   - Com "TEM" antes: o critério fica como "não provado neste Mac" (passo 0, item 5).

## Passo 3. Entrar no compartilhamento

Primeiro no Mac 1, depois no Mac 2 (o segundo junta a senha do restic que o primeiro criou):

```bash
api -X PUT -d '{"nome": "Mac do dono (teste)"}' http://127.0.0.1:$P1/api/entrada/nome
api -X PUT -d "{\"endereco\": \"$SERVIDOR\", \"conta\": \"perfis\"}" http://127.0.0.1:$P1/api/servidor
api -X POST http://127.0.0.1:$P1/api/servidor/testar-conexao
api -X PUT -d '{"ligado": true}' http://127.0.0.1:$P1/api/compartilhamento
api -X PUT -d '{"automatica": false}' http://127.0.0.1:$P1/api/atualizacao
api -X POST http://127.0.0.1:$P1/api/entrada/senha
api -X POST http://127.0.0.1:$P1/api/entrada/concluir
```

No Mac 2, o mesmo com `$P2` e o nome "Mac do sócio (teste)".

A atualização automática vem ligada quando o compartilhamento liga; o `PUT /api/atualizacao` acima a desliga para que nenhum Release novo troque o Manager ou o navegador no meio do teste. Confira nos dois Macs: `api http://127.0.0.1:$P1/api/atualizacao` (e `$P2`) tem de mostrar `"automatica": false`.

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

## Passo 8. Limpeza do teste

Na ordem. Cada item diz como conferir. A chave da VPS e a regra da política ficam até o passo 10.

1. Fechar tudo e arquivar os perfis de teste: em cada Mac, `POST /api/profiles/<id>/stop` no que estiver aberto e espere o envio. Depois arquive cada perfil de teste **num Mac só** (`POST /api/profiles/<id>/archive` no Mac 1): o arquivamento chega ao outro Mac pelo catálogo. No ensaio, arquivar de novo no outro Mac deixou a chamada presa por mais de 10 minutos. Passou se `GET /api/profiles` mostra `archived_at` nos dois perfis, nos dois Macs.
2. Encerrar os Managers do teste: `api -X POST http://127.0.0.1:$P/api/shutdown` nos dois. O `shutdown` para o servidor, mas a janela do app fica aberta: feche-a pelo caminho dentro da pasta do teste, `ssh $MAC1 'pkill -f "/cb-teste-dois-macs/ap[p]/"'` e o mesmo com `ssh2`. Nunca pelo nome ou pelo id do app, que pegaria o Manager de uso; o `[p]` evita que o `pkill` mate o próprio shell. Feche os túneis: `pkill -f "^ssh .*-L $P1:127.0.0.1:8080"` e o mesmo com `$P2`. Passou se `pgrep -fl cb-teste-dois-macs` não lista nada nos dois Macs.
3. Servidor: os dados do teste saem todos, porque o servidor estava vazio no passo 0: `ssh root@<vps> 'find /srv/perfis -mindepth 1 -delete && ls -A /srv/perfis'`. Passou se não lista nada.
4. Em cada Mac (`ssh $MAC1 ...` e `ssh2 ...`), o que o teste deixou, sempre conferindo com o `$R/retrato-antes-N.txt` daquele Mac:
   - `rm -rf "$HOME/cb-teste-dois-macs"` (app, dados, binário e extensão do teste).
   - `security delete-generic-password -s "CloakBrowser Manager: senha do restic"`: o passo 0 deu "sem", então o item é do teste. Nunca apague um item que já existia.
   - Se existe `$R/safe-storage-criado-N.txt` (o teste criou o "Chromium Safe Storage"; passo 2, item 4): `security delete-generic-password -s "Chromium Safe Storage"`. Se o retrato de antes dizia "TEM", não apague.
   - `denials`: se o retrato de antes dizia "~/.cloakbrowser: não existe", `rm -rf "$HOME/.cloakbrowser"`; se dizia "~/.cloakbrowser/denials: não existe", `rm -rf "$HOME/.cloakbrowser/denials"`. Se ela já existia, não mexa: a comparação abaixo mostra se o teste mudou a listagem (arquivo novo é recusa de licença no teste; arquivo que sumiu foi varrido por ser velho). Anote no resultado.
   - Pastas do app por id: para cada uma de `~/Library/Caches/dev.cloakbrowser.manager` e `~/Library/WebKit/dev.cloakbrowser.manager` que o retrato de antes dava como "não existe", `rm -rf` nela. Se existia, não mexa e anote.
   - Retrato de novo: `ssh $MAC1 'bash -s' < $REPO/scripts/dois_macs/retrato.sh > $R/retrato-depois-1.txt` (e o mesmo com `ssh2`, para o `-2`), e `diff $R/retrato-antes-N.txt $R/retrato-depois-N.txt`.
   - Passou se o `diff` não mostra nada nos dois Macs, ou só a linha de `denials` que já existia antes (anotada). O `authorized_keys` entra sem a linha do teste, então a chave que ainda está lá não conta.
   - Se o `security` reclamar de chaveiro trancado, peça ao dono (no Mac 2, ao sócio, pelo dono) para apagar o item no app Acesso às Chaves.

## Passos 9 e 10

A instalação de uso no Mac do sócio e a saída da IA estão no [roteiro da instalação de uso](teste-dois-macs-instalacao-de-uso.md).

## Resultado a preencher

| Item | Mac 1 → Mac 2 | Mac 2 → Mac 1 |
| --- | --- | --- |
| Recusado com aviso enquanto aberto no outro | | |
| Abas, cookie, login, senha, histórico, extensão | | |
| Impressão digital igual | | |
| Tempo para abrir no outro Mac (s) | | |
| Corrida: um 200 e um 409, três vezes | | |
| Chave fixa: "sem" e continua "sem" / falhou (criou) / não provado (já tinha) | | |

`.dmg` usado (SHA-256): 

Limpeza do teste: perfis arquivados ( ), servidor vazio ( ), retrato do Mac 1 igual ( ), retrato do Mac 2 igual ( ), `denials` e cache do app por id anotados ( ).

Instalação de uso e saída da IA: no [roteiro da instalação de uso](teste-dois-macs-instalacao-de-uso.md).
