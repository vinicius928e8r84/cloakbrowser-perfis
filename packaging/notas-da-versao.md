## CloakBrowser Manager @VERSAO@

Manager para Mac (chip Apple e Intel), em um único arquivo `.dmg`.

### Como instalar

1. Baixe o arquivo `.dmg` nesta página, em "Assets".
2. Abra o `.dmg` e arraste "CloakBrowser Manager" para a pasta Applications.
3. Abra o app uma vez. O macOS vai recusar, porque o app não tem assinatura da Apple. Clique em "Concluído" (ou "OK").
4. Abra **Ajustes do Sistema → Privacidade e Segurança**, role até a parte de segurança e clique em **Abrir mesmo assim** ao lado de "CloakBrowser Manager". O Mac pede a senha dele. Isso só é preciso na primeira vez.

Se preferir o Terminal, o mesmo se faz uma vez com `xattr -rc "/Applications/CloakBrowser Manager.app"`.

### Conferir o download

Baixe também o `SHA256SUMS` e rode, na pasta dos dois arquivos: `shasum -a 256 -c SHA256SUMS`.

### Navegador e licença

O navegador não vem dentro do `.dmg`. Ele é baixado na primeira vez que um perfil abre, e isso pede a chave de licença do CloakBrowser (em Configurações → Este Mac). O navegador só muda para a versão combinada do compartilhamento: com o compartilhamento ligado e a chave Pro, um Mac atrasado baixa a versão combinada sozinho, pelo caminho oficial, sem fechar perfil aberto.

### Atualização automática do Manager

Com o compartilhamento ligado, o Manager procura sozinho uma versão nova (ao abrir e de dez em dez minutos), baixa o `.dmg` desta página, confere o SHA-256 publicado e que o app não foi alterado depois de assinado (a assinatura é do próprio build, não da Apple), e só troca o app quando nenhum perfil está aberto. Se o app novo não abrir, o antigo volta. Se este Mac ficar com um Manager mais novo que o combinado e não conseguir regravar a versão combinada, ele recusa abrir perfis até alguém combinar a versão. Funciona com o app instalado em Applications; pode ser desligada em Configurações → Compartilhamento.
