# Conferência dos sites das listas sugeridas (ticket 70)

Cada um dos 600 sites (10 listas de 60) foi aberto numa janela nova, sem perfil, sem cookies e sem nunca digitar nada, num Chrome comum (Playwright, sem o motor do CloakBrowser), com o idioma do país da lista. Entrou na lista só o site que:

- respondeu com sucesso (código abaixo de 400) na página inicial;
- terminou numa página com conteúdo (a conferência lê o texto da página, 5 segundos depois de abrir);
- terminou no mesmo site ou, quando o site mudou de endereço dentro da mesma organização (por exemplo órgãos do governo que passaram para `gov.br` ou `gob.mx`), no endereço novo, marcado abaixo;
- não terminou numa página de login, de bloqueio contra robô, de domínio à venda nem de erro de certificado;
- não mostrava campo de senha como porta de entrada. Alguns sites têm um botão opcional de entrar no topo (por exemplo o YouTube), mas a página aparece inteira sem ele.

Sites que bloqueavam o navegador de teste (403, 401, pedido de verificação) foram trocados por outros que abrem. Isso diz que o site abre para um navegador comum numa rede comum; não prova que abre na rede de saída de cada proxy. Os sites de "conteúdo adulto" (marcas de bebida, revistas e uns poucos sites explícitos conhecidos, todos sem login) abrem do mesmo jeito; a conferência só abriu a página inicial e não clicou em nada.

Na coluna "Abriu em": `=` quer dizer o mesmo site; outro endereço quer dizer que ele redirecionou para lá.

Páginas de abertura com pouco texto, mas sem login: `canada.ca`, `pc.gc.ca`, `ontario.ca`, `statcan.gc.ca` e `elections.ca` mostram a tela de escolha de idioma do governo do Canadá.

Uma página por lista:

- [Geral (inglês)](geral.md)
- [Estados Unidos](us.md)
- [Brasil](br.md)
- [Reino Unido](gb.md)
- [Canadá](ca.md)
- [Portugal](pt.md)
- [Alemanha](de.md)
- [França](fr.md)
- [Espanha](es.md)
- [México](mx.md)
