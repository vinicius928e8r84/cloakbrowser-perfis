# Distribuição do Clocap

O código fica em `aquilesneri/multilogin`. A distribuição usa o repositório público separado `aquilesneri/clocap-atualizacoes`, sem código do projeto. Qualquer pessoa poderá baixar os pacotes. Não configure credenciais no app. Restrinja escrita no repositório de distribuição e proteja a conta com autenticação de dois fatores. A confiança depende desse repositório: o hash não é assinatura independente de autoria.

## Publicar

1. Escolha uma versão superior à instalada. No Mac use o DMG universal compilado pelo fluxo Release do privado com a tag `v1.2.3` ou compile localmente com `CB_VERSION=1.2.3 PYTHON=python3.12 bash packaging/build_macos.sh`. Inclua LICENSE e BINARY-LICENSE.md no volume de distribuição. Confirme a arquitetura do executável com `lipo -archs`. Para uma única arquitetura, substitua `universal` no nome final por `arm64` ou `x86_64`, conforme o resultado. No Windows rode `packaging/build_windows.ps1` com `CB_VERSION=1.2.3`. No Linux compile a imagem com `docker build --build-arg CB_VERSION=1.2.3 -t clocap:1.2.3 .` em checkout limpo e exporte com `docker save clocap:1.2.3 | gzip > dist_native/Clocap-1.2.3-linux.tar.gz`. Não inclua dados locais.
2. Reúna em `dist_native` os pacotes dos sistemas atendidos: `CloakBrowser-Manager-v1.2.3-universal.dmg`, `CloakBrowser-Manager-1.2.3-setup.exe` e/ou `Clocap-1.2.3-linux.tar.gz`. Verifique a versão interna de cada pacote antes de publicar. Teste a instalação em ambiente isolado.
3. Escreva as novidades em `notas.md`. Rode `python3.12 scripts/publicar_clocap.py 1.2.3 --notas notas.md` para verificar nomes e gerar as somas em memória temporária. Acrescente `--publicar` somente para distribuir. Requer o CLI do GitHub autenticado com permissão de escrita no destino. O script envia somente instaladores reconhecidos, notas e SHA256SUMS. Não substitua pacotes já publicados.
4. Para beta, use `1.2.4-teste.1` em todas as etapas. Para uma correção crítica use `--obrigatoria`: a instalação automática no Mac não depende do interruptor. A marca vale para essa publicação, não para as posteriores. Windows e Linux exibem o aviso e exigem instalação manual. Não há bloqueio de acesso.

## Receber

A primeira instalação precisa trazer o novo atualizador. O canal escolhe a maior versão compatível nas 100 publicações mais recentes, sem regressão. A beta é opcional; ao sair dela aguarde uma estável superior. Evite beta nos Macs com versões combinadas de produção. Em Software → Sistema também é possível consultar a main do Vinicius. Para aproveitar uma mudança, revise e integre no privado, teste e publique uma nova versão do Clocap. Não há mesclagem automática.

No Mac, instale em Aplicativos e feche os perfis para concluir. No Windows, confira SHA256SUMS e execute o instalador após fechar o app. No Linux, confira a soma, carregue o pacote com `docker load -i` e recrie o contêiner com a nova imagem e o mesmo volume de dados. Mantenha backup antes de atualizar: a restauração do aplicativo não desfaz migrações de dados.
