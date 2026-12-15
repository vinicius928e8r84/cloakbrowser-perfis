# Saúde da conexão

## Como testar um perfil

1. Abra o perfil e clique na conexão dele na lista. O teste pontual mostra a saída da configuração atual.
2. Escolha 15 minutos, 1 hora, 6 horas ou 24 horas e clique em **Iniciar**. Para comparar vários perfis, inicie cada um separadamente. Deixe o computador acordado e os perfis abertos.
3. Para comparar com a navegação, abra uma única aba em [IPLeak](https://ipleak.net/) no perfil, aguarde os testes e clique em **Ler IPLeak**. Repita após recarregar a aba no fim do período ou ao receber um alerta. O botão apenas lê a aba. Se a página estiver incompleta ou mudar de formato, confira os resultados diretamente nela.
4. Confira os horários, os IPs inicial e final, as trocas, as falhas e as lacunas. Confira também IP, WebRTC, DNS e IPv6 na leitura da aba. Os endereços DNS devem ser comparados com os resolvedores esperados pelo provedor. Uma contagem ou uma região diferente, isoladamente, é inconclusiva.
5. Anote o resultado antes de fechar o perfil ou iniciar outra medição. O painel mostra as 30 amostras mais recentes e os totais do período. **Parar** encerra a coleta e mantém o resumo enquanto o perfil estiver aberto.

## O que os indicadores medem

O monitor usa a proxy da abertura do perfil. Faz uma medição ao iniciar, outra a cada minuto e uma ao final. A consulta de IP pode recorrer a mais de um serviço externo e consumir tráfego. Fechar o painel deixa a coleta ativa. Fechar o perfil cancela as próximas medições. Uma requisição já enviada pode terminar em segundo plano. A conexão direta oferece teste pontual e leitura da aba.

O tempo de resposta inclui a consulta ao serviço de IP. Uma falha indica que aquela consulta não produziu um IP válido. A comparação da próxima saída usa o último IP válido. Uma lacuna representa um intervalo sem amostra, por exemplo durante a suspensão do Mac. Uma sessão com falhas ou lacunas merece outro teste, inclusive quando o IP final é igual ao inicial.

A leitura do IPLeak é uma fotografia da aba, com horário próprio. O teste da proxy é feito pelo servidor do painel, fora da aba. Conexões diferentes podem receber saídas distintas. Se houver divergência, confira a mesma sessão em [Whoer](https://whoer.net/) e [Pixelscan](https://pixelscan.net/fingerprint-check) e registre o horário. O monitor não acessa esses dois sites. IPv6 inacessível deve ser interpretado conforme o plano contratado.

## Opção de sessão da Evomi

Na edição de um perfil, o controle ao lado de **Puxar** começa desmarcado. Marcá-lo solicita uma [sessão bloqueada da Evomi](https://docs.evomi.com/proxy-instructions/residential-proxies/proxy-sessions/) na próxima geração. Se a saída ficar indisponível, a conexão pode parar. Essa opção não garante disponibilidade, IP fixo nem duração de 24 horas.

Apenas marcar a caixa não altera a proxy existente. Puxar preenche o formulário e salvar aplica a mudança. Antes de trocar uma configuração em uso, preserve o valor anterior em armazenamento seguro. Desmarcar a caixa só afeta a próxima geração. Para voltar à configuração original, restaure o valor anterior.

## Validação em ambiente de teste

Use perfis de teste e uma pasta de dados separada. Compare as quatro durações e registre o período efetivamente observado. Para uma janela completa sem interrupções, são esperadas 16, 61, 361 ou 1.441 amostras, respectivamente. Se a saída precisa permanecer igual, confira se houve zero trocas, falhas e lacunas. Uma simulação acelerada valida os horários e a contagem. A estabilidade do provedor requer uma sessão real.
