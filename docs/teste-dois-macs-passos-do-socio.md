# Teste dos dois Macs: o que o sócio faz

Uns 10 minutos antes do teste e 2 minutos depois. Durante o teste, o agente do dono entra pela rede privada num usuário separado do seu Mac, criado só para isso, e roda comandos nele: instala e usa o CloakBrowser Manager ali. Ele não entra no seu usuário de sempre nem tem senha de administrador. Como qualquer usuário Padrão do Mac, o de teste consegue ver a lista do que está na raiz da sua pasta pessoal, mas não abre Mesa, Documentos, Downloads nem Biblioteca, que são fechadas para outros usuários. O agente só mexe dentro do usuário de teste.

O dono manda junto deste texto o **comando** (uma linha só) que vai no passo 4. O comando real não fica neste repositório.

## Antes do teste

1. **Rede privada (Tailscale).**
   - Se o seu Mac já está na rede privada do dono (o dono confirma pelo nome `socio-mac`), pule para o passo 2.
   - Se não está: abra o e-mail de convite do Tailscale, clique em aceitar, instale o Tailscale (tailscale.com/download) e entre com a conta do convite.
2. **Usuário de teste.** Ajustes do Sistema › Usuários e Grupos › Adicionar Usuário. Tipo **Padrão** (não Administrador), nome `teste-cb`, uma senha qualquer que você guarde.
3. **Login Remoto só para esse usuário.** Ajustes do Sistema › Geral › Compartilhamento › Login Remoto: ligue e clique no ⓘ. Em "Permitir acesso para", escolha **Somente estes usuários** e deixe só `teste-cb` na lista. Deixe desligado "Permitir acesso total ao disco para usuários remotos".
4. **O comando.** Entre no usuário `teste-cb` (menu Apple › Encerrar sessão, ou a troca rápida de usuário), abra o app Terminal, cole o comando que o dono mandou e tecle Enter.
   - Deve aparecer: `Pronto: a chave do teste está no usuário teste-cb.` Mande essa linha ao dono.
   - O comando só deixa entrar quem vem do endereço da VPS do dono na rede privada. Quem entra roda comandos no usuário de teste, sem tela de terminal interativa e sem repassar porta nenhuma, a não ser a do Manager dentro do próprio Mac; não abre porta no seu Mac para outros aparelhos.
5. Deixe o Mac ligado na tomada, com o Tailscale ligado e o usuário `teste-cb` com a sessão aberta (a tela pode ficar bloqueada) até o dono avisar que acabou.

## Depois do teste

O dono avisa quando acabou. O agente já tirou a chave da VPS e a regra que deixava a VPS chegar ao seu Mac.

1. Volte ao seu usuário de sempre.
2. Ajustes do Sistema › Usuários e Grupos › ⓘ ao lado de `teste-cb` › **Apagar Usuário** › escolha **Apagar a pasta pessoal** › Apagar Usuário.
3. Se você não usa o Login Remoto para mais nada: Ajustes do Sistema › Geral › Compartilhamento › desligue Login Remoto.
4. Avise o dono que o usuário de teste foi apagado.

O que fica: o Tailscale ligado, para o Manager do seu usuário de sempre falar com o servidor dos perfis. Seu Mac alcança só esse servidor do lado do dono, e só para os arquivos dos perfis.
