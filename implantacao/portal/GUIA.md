# Clocap Browser | Portal de teste

**Roteiro para o Vinicim · cloacapbrowser.online**

O pacote instala uma cópia independente para homologação. A aplicação local atual, o serviço SFTP e os repositórios de backup já em uso ficam separados. O domínio foi escrito com **cloa** no início, conforme informado. Confirme a grafia no painel do registrador antes do DNS.

## O que será instalado

| Acesso | Endereço planejado | Destino |
|---|---|---|
| Todos, inclusive os dois sócios | `https://app.cloacapbrowser.online` | Caddy → serviço local na porta 19073 |
| API do site | `https://app.cloacapbrowser.online/v1/` | Mesmo serviço, sessão e origem do site |
| Tailscale opcional em Meu perfil para Admin | `https://NOME-DO-NO.REDE.ts.net:9443` | Mesma aplicação de cliente e mesma base, via serviço local na porta 19075 |
| Manutenção da VPS | Rede privada do Tailscale | Terminal da VPS, restrito aos operadores autorizados |

O Servidor HTTPS atende todas as contas. O Admin também pode usar Tailscale quando a segunda origem estiver configurada. Cada pessoa entra com seu próprio e-mail e senha. O portal só oferece planos Essencial, Plus e Pro. Não há modo Admin, console de fundadores ou rota para trocar a assinatura de outra conta. A API confere a sessão e os direitos sobre cada perfil. Nem o Tailscale nem a identidade de fundador concedem acesso a dados de terceiros.

Use duas contas Pro individuais para os sócios. O código interno legado `admin` corresponde ao plano Pro. Uma conta antiga marcada como `fundador` recebe somente o papel `pro` na sessão web. Isso preserva o identificador da conta e os perfis associados, sem editar dados do app original. Sessões do console privado antigo não são aceitas. Uma instalação nova não precisa criar fundadores.

Esta etapa cobre a web. Não há leitura de pastas do computador, abertura do navegador nativo, extração de cookies, cobrança bancária ou migração automática dos dados locais. Um perfil web contém nome, etiquetas, notas, vínculo de grupo e um pacote opcional. As atualizações de cadastro são enviadas ao salvar. A lista se atualiza a cada 15 segundos na aba visível se a opção estiver ativa. As versões anteriores só podem ser consultadas pelo titular. A reserva de edição dura 150 segundos e a tela tenta renová-la a cada 45 segundos.

**Não edite o mesmo perfil real nos dois sistemas.** As reservas deste piloto são independentes das travas do serviço anterior. Mantenha dados fictícios até definir a transferência e a autoridade única de gravação.

## 1. Conferir a VPS sem mudar serviços

O instalador atende Linux com systemd, Python 3.12 ou superior, ambiente virtual, `runuser`, `ss` e acesso ao índice de pacotes Python. Referência para homologação em Ubuntu 24.04. O Caddy e o Tailscale são configurados separadamente. Confira versão e recursos antes de escolher a VPS.

```bash
cat /etc/os-release
python3 --version
python3 -c 'import venv,ensurepip'
df -h /var/lib /opt
free -h
ss -ltn
tailscale status
```

Se o nó atual é dedicado ao armazenamento ou usa um segundo processo do Tailscale, identifique a rede de manutenção correta. Preserve os serviços do aplicativo atual. Confira se a porta local 19073 está livre. Para oferecer a segunda conexão, verifique também a porta local 19075 e a porta 9443 no nó Tailscale. Este instalador é para uma VPS sem instalação prévia do portal de teste. Se já implantou a versão com console separado, consulte a seção 4 antes de qualquer mudança.

O banco SQLite em modo WAL foi escolhido para uma única VPS de teste. Use disco local com criptografia em repouso. O piloto reserva um limite lógico de 2 GiB de versões e pacotes por titular e 32 MiB por envio. Planeje espaço para as cópias diárias e mais três vezes o tamanho da base durante a verificação. Monitore a ocupação. Os backups acumulam até a equipe definir retenção.

Em servidor Debian/Ubuntu compatível, instale as dependências que faltarem com o gerenciador da distribuição. Em Debian com Python anterior a 3.12, use outro host compatível ou ajuste o provisionamento em homologação.

```bash
apt-get update
apt-get install python3 python3-venv curl iproute2 util-linux ca-certificates
```

## 2. Conferir e instalar o pacote

Copie o arquivo `clocap-portal.tar.gz` e seu `.sha256` para uma pasta privada vazia na VPS. Use um canal confiável e compare o resumo com o original. Execute os blocos de instalação como administrador da VPS.

```bash
sha256sum -c clocap-portal.tar.gz.sha256
tar -xzf clocap-portal.tar.gz
cd clocap-portal
sha256sum -c SHA256SUMS
```

Escolha um dos modos de instalação. Para oferecer as duas opções em **Meu perfil → Conexão**, identifique o nó da rede privada destinado ao portal. O nome deve ter o formato `nome-do-no.rede.ts.net`. Confira se a identidade é a esperada, sem copiar a saída para mensagens ou capturas públicas.

```bash
NO=$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
echo "$NO"
tailscale serve status
```

Com o nó e as portas confirmados, instale as duas entradas de cliente.

```bash
test -n "$NO" && bash instalar.sh "$NO"
systemctl is-active clocap-portal@tailscale
```

Para instalar somente o site público, use `bash instalar.sh` sem argumento **em vez do bloco anterior**. A opção privada ficará indisponível. Nos dois casos, valide o serviço de cliente e o timer.

```bash
systemctl is-active clocap-portal@cliente clocap-copia.timer
systemctl list-timers clocap-copia.timer
```

O instalador cria o usuário de serviço `clocapweb`, o código em `/opt/clocap-portal`, as configurações em `/etc/clocap-portal` e os dados em `/var/lib/clocap-portal`. Ele recusa caminhos existentes. Se falhar, preserve a instalação parcial e confira a etapa antes de prosseguir. Ele não publica o DNS, não altera o firewall e não reinicia o Manager.

**Guarde uma cópia protegida de `/etc/clocap-portal/chave` separadamente da VPS e dos backups.** Use o cofre da equipe. A perda dessa chave impede a recuperação. Nunca a envie em mensagem, URL ou commit. A chave de 32 bytes pertence ao serviço com permissão 0400. Conteúdo, notas e pacotes são cifrados com AES-GCM. Metadados como nomes de pessoas, e-mails e nomes de grupos permanecem no banco. Proteja o volume e limite acesso ao sistema.

## 3. Criar contas e validar a cópia

Crie uma conta Pro para o teste. No uso real, execute o comando de criação uma vez para cada sócio com dados individuais. O e-mail e a senha são lidos com digitação oculta no terminal. Escolha senhas exclusivas e fortes. Não use a conta pessoal na homologação.

```bash
/opt/clocap-portal/operar.sh criar pro
systemctl start clocap-copia.service
systemctl status clocap-copia.service --no-pager
```

Também há `criar plus` e `criar essencial`. Caso seja necessário corrigir uma assinatura, o operador autorizado pode executar o comando de manutenção abaixo na VPS. Informe o e-mail no terminal e confira o plano antes de confirmar. A alteração encerra as sessões da conta e libera suas reservas.

```bash
/opt/clocap-portal/operar.sh assinatura pro ativa --sem-vencimento
```

São aceitos os planos `pro`, `plus` e `essencial`, os estados `ativa` e `suspensa` e uma das opções `--sem-vencimento` ou `--ate AAAA-MM-DD` com data em UTC. Esse comando não concede acesso administrativo.

Planos do Clocap seguem os limites de cadastro de 25 perfis no Essencial e 100 no Plus. O Pro não tem limite de quantidade de perfis. Grupos são gerenciados a partir do Plus. Os limites de armazenamento deste piloto são separados desses planos.

## 4. Separar a conexão opcional da manutenção da VPS

1. Mantenha o acesso de manutenção existente via terminal privado. Confirme a identidade de cada operador e o acesso de recuperação antes de alterar regras de rede. Restrinja a permissão de manutenção a quem realmente opera a VPS. Para quem usa [Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh), confira a permissão de rede e as regras SSH.
2. O site público dispensa Tailscale. Para o acesso opcional, autorize apenas os dispositivos desejados para o serviço HTTPS na porta 9443 do nó. Não inclua SSH nem outras portas nessa permissão. Revise acessos amplos na [política do Tailscale](https://tailscale.com/docs/features/access-control/grants). Habilite MagicDNS e HTTPS. Confira a porta antes de publicar com [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve). Não use Funnel. Para um nó dedicado, execute no host correspondente depois de validar que 9443 está livre.

```bash
tailscale serve status
tailscale serve --bg --https=9443 http://127.0.0.1:19075
tailscale serve status
```

   Verifique que a URL exibida é a mesma de `NUVEM_ORIGEM` em `/etc/clocap-portal/tailscale`. De outro dispositivo autorizado, valide `/v1/saude` nessa URL. As duas origens devem repassar o Host original com a porta correta. Os dois serviços usam o mesmo diretório, chave e banco, ambos em modo cliente. Não forneça um domínio privado para administração do Clocap.

3. Se uma cópia antiga deste piloto já estiver instalada, faça uma cópia verificada antes da troca. Identifique o serviço privado antigo e o mapeamento no `tailscale serve status`. Só desative o encaminhamento antigo se for exclusivo desse piloto, após confirmar o acesso alternativo à VPS. Em uma implantação antiga padrão, o serviço é `clocap-portal@privado` e a porta do Serve é 8443. Preserve outros serviços. Este pacote recusa instalar por cima de caminhos existentes. Valide em uma instalação limpa e restaure a cópia em pasta separada antes de migrar.
4. Teste a manutenção pelo terminal privado e o site em um navegador sem Tailscale. A tela web deve ser a mesma nos dois casos. O gerenciamento de contas de terceiros fica fora do navegador.

## 5. Publicar apenas o site de teste

A Cloudflare é opcional. No provedor que já responde pelo DNS de `cloacapbrowser.online`, crie somente o registro abaixo depois de confirmar com o dono.

| Tipo | Nome | Valor | TTL |
|---|---|---|---|
| A | app | IPv4 público da VPS confirmado pelo provedor | Automático |

O endereço privado do Tailscale não serve para esse registro. Só adicione AAAA se houver IPv6 público testado. Preserve os demais registros, inclusive os de e-mail. Se o domínio já usa a Cloudflare, comece em [Somente DNS](https://developers.cloudflare.com/dns/proxy-status/). [Como cadastrar o subdomínio](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-subdomain/). Se a VPS não tiver endereço público acessível, reavalie com o responsável pela rede antes de publicar.

Permita entrada pública apenas para o proxy web nas portas 80 e 443, preservando os acessos administrativos privados existentes. O serviço web escuta apenas no endereço local da VPS, na porta 19073 e, opcionalmente, na porta 19075. Não abra essas portas ao público. Não encaminhe o Manager de desktop, SFTP ou painel administrativo. Se 80 e 443 já estiverem com outro proxy, use o proxy existente com o mesmo destino local, Host original e HTTPS, sem disputar essas portas.

Para Caddy em Linux, siga a [instalação oficial](https://caddyserver.com/docs/install) se necessário. O arquivo `Caddyfile.clocap` contém um bloco novo para o site. Faça uma cópia da configuração atual, inclua o bloco apenas uma vez, valide e só então recarregue.

```bash
cp -p /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.antes-clocap-$(date +%s)"
install -m 0644 Caddyfile.clocap /etc/caddy/ClocapPortal
grep -qxF 'import ClocapPortal' /etc/caddy/Caddyfile || printf '\nimport ClocapPortal\n' >> /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
curl -fsS https://app.cloacapbrowser.online/v1/saude
curl -sS -o /dev/null -w '%{http_code}\n' https://app.cloacapbrowser.online/v1/administracao
```

O [HTTPS automático do Caddy](https://caddyserver.com/docs/automatic-https) depende de DNS e conectividade externos. Espere uma confirmação de saúde com `ok` verdadeiro e código 404 na segunda consulta. Uma consulta a `/v1/painel` sem login deve retornar 401. Se houver 400, confira o nome, a porta e o cabeçalho Host preservado pelo proxy. Não desative a validação de origem.

## 6. Aceite antes de dados reais

- [ ] Verificar o login no site sem Tailscale e manter conectado após recarregar. Usar a conta Pro de teste correspondente ao sistema e conferir o nome e a patente.
- [ ] Em **Meu perfil → Conexão**, confira que a conta Pro vê somente Servidor HTTPS. Para validar a troca nas duas direções, use uma conta Admin em ambiente isolado. Testar com o aparelho conectado e depois sem a rede. Se o navegador pedir permissão para alcançar a rede local, ela é necessária para a verificação do destino privado. Quando a verificação falhar, a conexão ativa deve continuar.
- [ ] Confirmar que a troca, feita por POST com autorização de uso único de 30 segundos, mantém a identidade, o plano e os mesmos dados. A sessão anterior deve deixar de funcionar. A preferência fica registrada na conta. Abrir um endereço diretamente usa a rede daquele endereço. Em caso de perda da rede privada, abra o endereço público e faça login.
- [ ] Criar dois perfis fictícios. Compartilhar um em grupo, validar leitura e edição com outra conta de teste. O perfil pessoal precisa permanecer oculto.
- [ ] Abrir o mesmo perfil em dois navegadores. A segunda edição deve aparecer bloqueada. Salvar na primeira janela, atualizar a segunda e conferir a nova versão.
- [ ] Enviar e baixar um arquivo inofensivo de teste, comparar o SHA-256 e recuperar a versão anterior. O site guarda o arquivo sem executá-lo ou abrir uma sessão de navegador.
- [ ] Revogar uma sessão. O próximo pedido daquela sessão deve pedir login. As sessões de outras contas devem continuar.
- [ ] Testar plano vencido e rejeição de requisições com origem diferente. Conferir que não existe área Admin, com ou sem Tailscale, inclusive após recarregar e em Dispositivos. O endereço /v1/administracao deve retornar 404.
- [ ] Fazer um backup e validar a restauração abaixo em pasta separada. Confirmar também a segunda cópia fora do servidor.

## 7. Backup, restauração e retorno

O timer gera uma cópia criptografada diariamente a partir de 03h10 UTC, com variação de até cinco minutos. O processo verifica a integridade do SQLite e compara a cópia decifrada com o snapshot. Agende uma segunda cópia dos arquivos `.clobak` em armazenamento independente. Mantenha a chave em outro local protegido. Configure monitoramento do timer, erros, espaço em disco e alertas de falha antes de liberar clientes.

```bash
systemctl start clocap-copia.service
journalctl -u clocap-copia.service -n 30 --no-pager
BASE=/var/lib/clocap-portal
COPIA=$(find "$BASE/copias" -name '*.clobak' -type f | sort | tail -1)
test -n "$COPIA" && /opt/clocap-portal/operar.sh restaurar "$COPIA" "$BASE/prova-$(date +%s)"
```

A restauração recusa um destino existente, verifica a chave e a base e encerra sessões e reservas na cópia. Para recuperar após perda da VPS, prepare um ambiente isolado com a chave original e um diretório de dados novo. Valide a cópia antes de trocar `NUVEM_DADOS` no arquivo `comum` e reiniciar cada serviço de cliente instalado. Preserve a base anterior.

Se precisar interromper o piloto, desative apenas o encaminhamento novo do proxy, valide a configuração e recarregue. Se o encaminhamento 9443 foi criado exclusivamente para este piloto, desligue-o com `tailscale serve --https=9443 off` e pare a instância opcional com `systemctl disable --now clocap-portal@tailscale`. Pare o serviço e o timer do piloto com `systemctl disable --now clocap-portal@cliente clocap-copia.timer`. Mantenha dados, chave e backups para análise. O app instalado continua no fluxo anterior.

## 8. Antes da integração com o aplicativo

Inventarie perfis, titulares e grupos com o dono dos dados. Faça uma cópia verificada do serviço antigo. Em homologação, mapear cada titular, comparar versões e testar acesso, tamanho de pacotes e recuperação. Defina um único serviço responsável pelas reservas durante a troca. O site deste pacote não faz escrita no repositório antigo. Mantenha o aplicativo intocado até aprovação da fase nativa e de uma janela de migração.

O portal valida plano e data a cada solicitação autenticada. Cobrança, pagamento, recuperação de senha por e-mail, política de retenção, auditoria externa e dimensionamento em carga real ficam para as decisões de produção.
