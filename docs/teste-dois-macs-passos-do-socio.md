# Teste dos dois Macs: o que o sócio faz

Uns 10 minutos antes do teste e 2 minutos depois. O teste roda no seu usuário de sempre do Mac; não há usuário novo para criar.

O dono manda junto deste texto o **comando** (uma linha só) que vai no passo 3. O comando real não fica neste repositório.

## O que o agente faz no seu Mac

Durante o teste, o agente do dono entra pela rede privada **no seu usuário** e roda comandos nele, como se fosse você no Terminal. A chave que o comando põe só entra vindo da VPS do dono, não abre tela de terminal interativa e não repassa porta nenhuma, a não ser a do Manager dentro do próprio Mac. Ela não tem senha de administrador.

O que ele faz:
- cria a pasta `cb-teste-dois-macs` na sua pasta pessoal e põe nela tudo do teste: uma cópia do CloakBrowser Manager, os dados, o navegador e dois perfis de teste;
- abre essa cópia do Manager, que mostra janelas na sua tela (do Manager e do navegador): não feche nem use essas janelas até o fim;
- abre só sites públicos de teste, sem conta real;
- se o teste criar o item "CloakBrowser Manager: senha do restic" no seu chaveiro, apaga esse item no fim. Se o item já existir antes, o agente para e não usa.

O que ele não toca:
- o seu Manager de uso, o app dele e os seus perfis (`~/Library/Application Support/CloakBrowser Manager`);
- a pasta `~/.cloakbrowser` (o navegador e a licença de uso);
- os seus documentos, a sua Mesa, Downloads, fotos, e-mails e os outros itens do chaveiro;
- as outras linhas do seu `~/.ssh/authorized_keys`.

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

## Depois do teste

O dono avisa quando acabou. O agente já apagou a pasta `cb-teste-dois-macs`, tirou a chave da VPS do seu `authorized_keys` e a regra que deixava a VPS chegar ao seu Mac.

1. Se você não usa o Login Remoto para mais nada: Ajustes do Sistema › Geral › Compartilhamento › desligue Login Remoto. Se ele já estava ligado antes, volte como você anotou.
2. Se quiser conferir: no Terminal, `grep -c cb-teste-dois-macs ~/.ssh/authorized_keys` deve dar `0`, e `ls ~/cb-teste-dois-macs` deve dizer que não existe.
3. Avise o dono.

O que fica: o Tailscale ligado, para o seu Manager falar com o servidor dos perfis. Do lado do dono, seu Mac alcança só esse servidor, e só para os arquivos dos perfis. A VPS não alcança mais o seu Mac.
