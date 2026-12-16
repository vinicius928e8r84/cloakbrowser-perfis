# Teste de aceitação com os dois Macs

Roteiro à mão para o dono e o sócio, cada um no seu Mac, antes de compartilhar perfis de verdade. Vem da spec "Aquecimento, uso com trava e perfis compartilhados entre dois Macs" (issue 46) e da decisão "O perfil copiado fica igual no Mac do sócio?" (issue 17).

Aqui o perfil vai pelo próprio Manager: **fechar envia, abrir baixa**. Nada de AirDrop, `.tgz` nem cópia de pasta.

Duração: uns 45 minutos. Mac 1 é o do dono; Mac 2, o do sócio. Os comandos vão no app Terminal, na pasta do Manager (a do código).

## Regras do teste

- Só um perfil de teste, criado para isto. Nenhum perfil de uso é aberto, copiado ou mexido.
- Nada de conta real: os sites abaixo são públicos e de teste.
- Nada é apagado. O perfil de teste pode ficar onde está no fim.
- Não troque a versão do navegador nem deixe nada se atualizar. Se o Manager oferecer atualizar, recuse. A atualização automática vem ligada assim que o compartilhamento liga: logo depois de ligar a opção, em cada Mac, desmarque "Atualizar este Mac sozinho" (Configurações › Software › Atualização) e confira que ficou desmarcada.
- O compartilhamento fica desligado em cada Mac pela opção do próprio Mac. Ligue a opção nos dois Macs só para este teste e desligue de novo se o resultado for "segura".
- O teste só vale quando o Manager já empresta perfis (trava, enviar ao fechar, baixar ao abrir). Antes disso, os passos 3 em diante não têm como rodar; os passos 0, 1 e 2 já servem.

## Passo 0. Versões iguais nos dois Macs

Em cada Mac, na pasta do Manager:

```bash
git describe --tags --always
.venv/bin/python -m scripts.medicao.medir_abertura --rodadas 1 --espera 1 | head -6
```

O segundo comando mostra o macOS, a versão do navegador e as versões dos pacotes `cloakbrowser` e `playwright`. Anote as quatro versões (Manager, navegador, pacote do navegador, Playwright) dos dois Macs.

**Segura o compartilhamento:** qualquer uma das quatro diferente entre os dois Macs. Iguale antes de seguir.

## Passo 1. Linha de base: como o Manager de hoje abre

Com **este Manager, antes de ligar o compartilhamento**, em cada Mac. Feche os perfis de uso antes (o teste usa uma vaga da licença) e não mexa no Mac durante a medição.

```bash
.venv/bin/python -m scripts.medicao.medir_abertura --rodadas 3
```

A licença vem da variável `CLOAKBROWSER_LICENSE_KEY` do Terminal, como o Manager a lê (o comando não lê a pasta de dados do Manager). Se você pôs a chave só nas Configurações do Manager, exporte-a nesse Terminal antes, sem escrevê-la em arquivo do repositório.

O comando abre um perfil de teste numa pasta temporária, mede o tempo até a janela ficar pronta e, 30 segundos depois, os processos e a memória. Ao fim, remove a pasta temporária. Ele não lê nem escreve nos perfis de uso nem na pasta de dados do Manager, e não baixa navegador.

Anote a **mediana** de abrir (segundos) e de memória (MB) de cada Mac. É a coluna "Hoje" da tabela do fim.

## Passo 2. A chave fixa de senhas e cookies

Em cada Mac, com o Manager já aberto pelo menos uma vez:

```bash
security find-generic-password -s "Chromium Safe Storage" >/dev/null 2>&1 && echo "TEM o item" || echo "sem o item (certo)"
```

O comando não mostra nenhuma senha.

**Segura o compartilhamento:** aparecer "TEM o item" em qualquer Mac, agora ou depois de abrir o perfil de teste. Quer dizer que o navegador voltou a usar o Keychain em vez da chave fixa.

## Passo 3. Mac 1: criar o perfil de teste e usá-lo

1. Ligue a opção de compartilhamento neste Mac e desmarque "Atualizar este Mac sozinho". Crie o perfil **teste-dois-macs**. Deixe "restaurar sessão" ligado. Crie sem proxy.
2. Extensão: crie a pasta do contador e adicione ao perfil pelo Manager (a extensão é copiada para dentro do perfil).

```bash
mkdir -p ~/contador-de-teste && cd ~/contador-de-teste
cat > manifest.json <<'EOF'
{"manifest_version":3,"name":"Contador de teste","version":"1.0","permissions":["storage"],"action":{"default_popup":"popup.html"}}
EOF
cat > popup.html <<'EOF'
<!doctype html><meta charset="utf-8"><body style="font:20px sans-serif;padding:12px;width:160px">Contador: <b id="n">?</b><script src="popup.js"></script></body>
EOF
cat > popup.js <<'EOF'
chrome.storage.local.get({n:0}, r => { const n = r.n + 1; chrome.storage.local.set({n}); document.getElementById('n').textContent = n; });
EOF
```

3. Cronômetro (o do celular): clique em Abrir e pare quando a janela estiver pronta. Anote os segundos e as etapas que o botão mostrou ("Pegando a trava…", "Baixando…", "Abrindo…").
4. **Cookie com validade:** abra `https://httpbin.org/response-headers?Set-Cookie=teste%3Dviagem%3B%20Max-Age%3D2592000` e depois `https://httpbin.org/cookies`. Deve aparecer `"teste": "viagem"`.
5. **Login só com cookie de sessão:** abra `https://the-internet.herokuapp.com/login`, entre com usuário `tomsmith` e senha `SuperSecretPassword!` e, quando o navegador perguntar, clique em **Salvar senha**. Esse site mantém o login só com cookie de sessão.
6. **Histórico:** visite `https://example.com/` e `https://httpbin.org/html`.
7. **Extensão:** clique no ícone do Contador três vezes. Deve mostrar 3.
8. **Abas:** deixe abertas três: `httpbin.org/cookies`, a página logada do the-internet e `example.com`.
9. **Impressão digital:** abra `https://browserleaks.com/javascript` (anote User Agent, fuso e idioma), `https://browserleaks.com/webgl` (anote "Unmasked Renderer") e `https://browserleaks.com/canvas` (anote o hash do canvas).
10. **Controle:** feche pelo Manager, espere o envio terminar, abra de novo neste mesmo Mac e confira que o login do the-internet continua. Se cair aqui, o problema não é a troca de Mac: anote e pare.
11. Com só este perfil aberto, espere 30 segundos e rode, em outro Terminal:

```bash
ps -axo rss=,command= | grep '[C]hromium.app/' | awk '{s+=$1; n++} END {printf "%d processos, %.0f MB\n", n, s/1024}'
```

12. Feche o perfil pelo botão do Manager e espere o envio terminar (o perfil sai de "Enviando" e a trava é solta).

## Passo 4. Mac 2: ver a trava, baixar e abrir

1. Ligue a opção de compartilhamento neste Mac e desmarque "Atualizar este Mac sozinho". Na lista, **teste-dois-macs** aparece como perfil novo, com o selo do Mac em que nasceu. Nada foi copiado à mão.
2. Cronômetro: clique em Abrir e pare quando a janela estiver pronta. Anote os segundos totais e, separado, o tempo de "Baixando…" (só se anota; não segura).
3. Confira, um por um:
   - As três abas voltaram.
   - O cookie `teste=viagem` aparece em `httpbin.org/cookies`.
   - O the-internet continua logado (cookie de sessão).
   - A senha salva aparece em `chrome://password-manager/passwords`.
   - O histórico mostra `example.com` e `httpbin.org` em `chrome://history`.
   - A extensão está lá e o Contador mostra 4 no próximo clique.
4. Impressão digital: refaça os três sites do passo 3.9 e compare com os números do Mac 1: User Agent, fuso, idioma, "Unmasked Renderer" e hash do canvas.
5. Memória: espere 30 segundos e rode o comando do passo 3.11. Anote.
6. Rode o Passo 2 de novo.
7. Feche pelo Manager e espere o envio terminar.

## Passo 5. A trava e a volta ao Mac 1

1. No Mac 1, antes de abrir: o perfil mostra o que mudou no Mac 2? Abra e confira que o Contador mostra 5 e que o histórico tem as visitas do Mac 2.
2. Com o perfil aberto no Mac 1, olhe o Mac 2: o perfil deve aparecer com cadeado e o nome do Mac 1, com "Em uso" no lugar de "Abrir". Feche no Mac 1 e confira que o cadeado some no Mac 2 em até 30 segundos.

## Passo 6. Depois: medir de novo

Em cada Mac, com a opção ligada e os perfis de uso fechados:

```bash
.venv/bin/python -m scripts.medicao.medir_abertura --rodadas 3
```

Anote as medianas na coluna "Com compartilhamento" da tabela. O tempo de baixar o perfil aparece no Manager e é anotado à parte; o comando o mostra como "não medido" enquanto ele não o conhece.

## O que segura o compartilhamento

Qualquer linha marcada "segura" que der "não" ou "em parte" impede ligar o compartilhamento.

| Item | Como conferir | Segura? |
| --- | --- | --- |
| Abas abertas voltam | passo 4.3 | sim |
| Cookie com validade chega | passo 4.3 | sim |
| Senha salva aparece no Mac 2 | passo 4.3 | sim |
| Histórico chega | passo 4.3 | sim |
| Extensão chega e o contador continua | passo 4.3 | sim |
| Impressão digital igual (agente, GPU informada, canvas, fuso, idioma) | passo 4.4 | sim: qualquer diferença |
| Abrir até a janela pronta, no máximo 20% pior que a linha de base | passos 1 e 6 | sim |
| Memória com janela 30 s depois, no máximo 20% pior que a linha de base | passos 1 e 6 | sim |
| Versões iguais nos dois Macs | passo 0 | sim |
| Chave fixa em uso (sem o item "Chromium Safe Storage" no Keychain) | passos 2 e 4.6 | sim |
| Login só com cookie de sessão não cai ao trocar de Mac | passo 4.3 | sim |
| Tempo de baixar o perfil | passo 4.2 | não: só se anota |
| Trava e cadeado aparecem e somem | passo 5 | não, mas confira |

## Resultado a preencher

| Medida | Mac 1 hoje | Mac 1 com compartilhamento | Mac 2 hoje | Mac 2 com compartilhamento |
| --- | --- | --- | --- | --- |
| Abrir até a janela pronta (s, mediana) | | | | |
| Memória 30 s depois (MB, mediana) | | | | |
| Tempo de baixar (s) | não se aplica | | não se aplica | |

Versões (Manager, navegador, pacote, Playwright), Mac 1: ______  Mac 2: ______

Impressão digital, Mac 1 e Mac 2 (agente, GPU, canvas, fuso, idioma): ______

Outras observações (pedidos do macOS, erros, algo estranho): ______

Decisão: ( ) segura, não liga  ( ) passou em tudo, o dono decide ligar a opção nos dois Macs.
