# Teste dos dois Macs: o que o sócio faz

Uns 10 minutos antes do teste e 5 minutos depois. O teste roda no seu usuário de sempre do Mac; não há usuário novo para criar. Depois do teste, o agente troca o seu CloakBrowser Manager pelo novo, já ligado ao servidor dos perfis do dono (veja "Depois do teste: o Manager novo").

O dono manda junto deste texto o **comando** (uma linha só) que vai no passo 3. O comando real não fica neste repositório.

## O que o agente faz no seu Mac

Durante o teste e a troca do Manager, o agente do dono entra pela rede privada **no seu usuário** e roda comandos nele, como se fosse você no Terminal. A chave que o comando põe só entra vindo da VPS do dono, não abre tela de terminal interativa e não repassa porta nenhuma, a não ser a do Manager dentro do próprio Mac. Ela não tem senha de administrador.

O que ele faz:
- cria a pasta `cb-teste-dois-macs` na sua pasta pessoal e põe nela tudo do teste: uma cópia do CloakBrowser Manager, os dados, o navegador e dois perfis de teste;
- abre essa cópia do Manager, que mostra janelas na sua tela (do Manager e do navegador): não feche nem use essas janelas até o fim;
- abre só sites públicos de teste, sem conta real;
- se o teste criar o item "CloakBrowser Manager: senha do restic" no seu chaveiro, apaga esse item no fim. Se o item já existir antes, o agente para e não usa. O mesmo com o item "Chromium Safe Storage": se o teste o criar, ele é apagado no fim;
- o navegador do teste cria a subpasta vazia `~/.cloakbrowser/denials`, se ela não existir (é onde ele anota licença recusada). Se ela não existia antes, o agente a apaga no fim.

O que ele não toca durante o teste:
- o seu Manager de uso, o app dele e os seus perfis (`~/Library/Application Support/CloakBrowser Manager`);
- a pasta `~/.cloakbrowser` (o navegador e a licença de uso), fora a subpasta `denials` acima;
- os seus documentos, a sua Mesa, Downloads, fotos, e-mails e os outros itens do chaveiro;
- as outras linhas do seu `~/.ssh/authorized_keys`.

Antes e depois do teste, o agente tira um retrato dessas pastas (quantos arquivos e um resumo do conteúdo, sem ler nada para fora) e confere que são iguais.

A chave deixa rodar comandos como você; o limite acima é o que o roteiro do agente segue, e tudo o que ele roda fica registrado no relatório do teste. Se preferir, acompanhe pela tela.

## Antes do teste

1. **Rede privada (Tailscale).**
   - Se o seu Mac já está na rede privada do dono (o dono confirma pelo nome `socio-mac`), pule para o passo 2.
   - Se não está: abra o e-mail de convite do Tailscale, clique em aceitar, instale o Tailscale (tailscale.com/download) e entre com a conta do convite.
2. **Login Remoto só para o seu usuário.** Ajustes do Sistema › Geral › Compartilhamento › Login Remoto: ligue e clique no ⓘ. Em "Permitir acesso para", escolha **Somente estes usuários** e deixe só o seu usuário na lista. Deixe desligado "Permitir acesso total ao disco para usuários remotos". Se o Login Remoto já estava ligado, anote como estava, para voltar depois.
3. **O comando.** No seu usuário, abra o app Terminal, cole o comando que o dono mandou e tecle Enter.
   - Deve aparecer: `Pronto: a chave do teste está no usuário <seu usuário>.` Mande essa linha ao dono.
4. **Feche o seu CloakBrowser Manager**, se estiver aberto: a cópia do teste usa a mesma porta e não abre com ele aberto. Não abra o seu até o dono avisar que acabou.
5. Deixe o Mac ligado na tomada, com o Tailscale ligado e a sua sessão aberta (a tela pode ficar bloqueada) até o dono avisar que acabou.

## Depois do teste: o Manager novo

Terminado o teste e apagada a pasta `cb-teste-dois-macs`, o agente troca o seu Manager:

- o seu app antigo, os seus perfis e dados (`~/Library/Application Support/CloakBrowser Manager`) e a pasta `~/.cloakbrowser` vão, sem apagar nada, para a pasta `cb-antigo-<data>` na sua pasta pessoal. O dono só decide apagar depois que você confirmar que não perdeu nada;
- instala em `/Applications` o mesmo CloakBrowser Manager do teste, com a licença do dono, ligado ao servidor dos perfis;
- confere que vocês dois usam o Manager ao mesmo tempo: um perfil criado num Mac aparece no outro, e o mesmo perfil não abre nos dois de uma vez.

Os perfis do Manager antigo não passam sozinhos para o novo; ficam guardados em `cb-antigo-<data>`. Se precisar de algum, fale com o dono.

## Quando o dono avisar que acabou

O agente já tirou a chave da VPS do seu `authorized_keys` e a regra que deixava a VPS chegar ao seu Mac. A IA não entra mais no seu Mac.

1. Se você não usa o Login Remoto para mais nada: Ajustes do Sistema › Geral › Compartilhamento › desligue Login Remoto. Se ele já estava ligado antes, volte como você anotou.
2. Se quiser conferir: no Terminal, `grep -c cb-teste-dois-macs ~/.ssh/authorized_keys` deve dar `0`, e `ls ~/cb-teste-dois-macs` deve dizer que não existe.
3. Abra o CloakBrowser Manager (o novo, em Aplicativos) e veja se está tudo certo. Diga ao dono se falta algo do antigo.

O que fica: o Tailscale ligado e o Manager novo, que fala com o servidor dos perfis e mostra os perfis compartilhados com o dono. Do lado do dono, seu Mac alcança só esse servidor, e só para os arquivos dos perfis. A VPS não alcança mais o seu Mac.
