# Autonomia de perfis — plano de implantação

Escopo: cópia experimental local. Não é atualização nem máquina virtual remota. O navegador ainda consome CPU e memória do Mac.

## Ordem de integração e acompanhamento

Este plano descreve o laboratório de referência. A presença de código em uma fase não equivale ao aceite em navegador real. Os números abaixo identificam as tarefas do GitHub privado.

- #1 → #2 e #5: após o isolamento, iniciar controle e memória em paralelo.
- #2 → #3 e #4: o visualizador e a verificação compartilham o contrato de sessão. O primeiro pacote do servidor já inclui a leitura de alvos para manter o contrato executável.
- #3 e #5: a interface de histórico utiliza o visualizador; a persistência pode avançar separadamente.
- #2 e #5 → #6: o resumo precisa dos estados de sessão e a fila precisa de retomada segura. Não habilitar uma fila só porque o resumo existe.
- #3, #4, #5 e #6 → #7: regressões podem rodar a cada entrega. Só aceitar a versão depois dos ensaios de todas as fases.

Cada entrega é um commit rastreável na branch de trabalho `agente/codex-autonomia-fases`. Nenhuma mudança entra automaticamente na versão comum.

## 0. Isolar — preparado

1. Manter a cópia com ambiente Python próprio e somente o remoto privado para publicar a branch de trabalho autorizada. Usar bibliotecas já instaladas apenas para leitura. Guardar dados de testes em `.test-data` fora do controle de versão.
2. No futuro ensaio visual, reservar porta livre exclusiva e diretório vazio. Não configurar sincronização, restauração de perfis reais ou atualização automática.
3. Confirmar Teste-MacBook e Usuário Pro no navegador de entrega. Sem essa validação, não apresentar prévia.

## 1. Controle — implementado para abertura nativa pela API

1. Iniciar sem janela. Não gravar prévias periódicas nessa sessão.
2. Observar sem interferir. Ao interagir, interromper conexões do agente que passam pelo gerenciador. Rejeitar comandos de outro operador. Não repetir comandos após a liberação.
3. Liberar a reconexão. O agente externo ainda precisa suportar reconexão. Não se trata de revogar a conta do agente nem de sair dos sites.
4. Em Abrir perfil, alertar sobre edições pendentes, fechar o navegador anterior e reabrir em janela com o canal de automação do gerenciador bloqueado.
5. Pendente: comprovar com o agente real que ele usa esse canal, para de executar e não repete operações. Incluir aquecimento, abertura automática e preparação interna apenas após adaptar cada rotina ao contrato.

## 2. Visualizador — implementado, aguardando medição

1. JPEG em memória, uma requisição de cada vez, sem consultas do visualizador com a página oculta. Espera mínima de 100 ms mais captura e rede; não é vídeo contínuo.
2. Selecionar por identificador de aba, exibir domínio sem endereço completo, voltar, avançar, recarregar, clicar, rolar e digitar. Sem foco identificado, escolher uma aba. Limite atual: 36 abas listadas.
3. Testar ampliação, zoom, acentos, rolagem rápida, menus, abas do mesmo domínio e navegação concorrente. Mudanças de conteúdo sem troca de endereço ainda podem invalidar o alvo.
4. Medir latência, imagens por segundo e memória por 15 minutos. Decidir sobre vídeo após medir. Não registrar imagens de autenticação.

## 3. Conferência — primeira integração de leitura

1. A ação `conferir` compara origem HTTPS, papel e rótulo exatos. Distingue visível, ausente, ambíguo, não confirmado e origem divergente. Qualquer resultado diferente de `visivel` interrompe a automação e indica Aguardando você. Também existe a ação `aguardando`.
2. Pendente: adotar o contrato nos roteiros. Confirmar autorização, conta, loja, campo e valor anterior. Não salvar se houver dúvidas ou se o valor já estiver certo. Autenticação fica com o titular na janela local.
3. Vincular prova de resultado a cada roteiro, reler o estado salvo e impedir gravação duplicada. Um elemento visível não comprova identidade ou persistência.

## 4. Memória e retomada — histórico parcial

1. O painel consulta etapas já persistidas da loja e mostra a última marcada como concluída. Não confundir com progresso da execução atual.
2. O diário local separa perfil e execução (UUID), versão numérica, lista ordenada de etapas e revisão. Na rota `/api/profiles/{perfil}/execucoes/{execucao}`, GET lê o progresso e PUT registra transições para quem pode editar. Inicie com `versao`, `etapas` e `revisao: 0`. Depois repita a versão e a lista com a revisão retornada, `etapa` e `estado`. Os estados são `em_andamento`, `aguardando`, `nao_confirmado` e `confirmado`. Uma confirmação declarada pelo roteiro conta no percentual, mas não é prova independente. Revisões antigas não avançam. O diário não executa ações. O painel consulta `GET /api/profiles/{perfil}/execucoes` para mostrar as dez tentativas mais recentes. Após `aguardando` ou `nao_confirmado`, o roteiro deve registrar `reconferindo` antes de confirmar, sem repetir a gravação. Esta transição não prova que o roteiro releu o site. Na publicação da loja, cada tentativa cria seu próprio diário para políticas, produtos e tema. A repetição explícita abre uma nova tentativa e relê o destino; não transforma a tentativa incerta anterior em sucesso. Os demais roteiros não estão cobertos.
3. Após reconectar, conferir contexto e última etapa comprovada. Em resultado incerto, consultar antes de repetir. Testar reinício, falta de rede e edição manual concorrente.

## 5. Paralelismo e alertas — isolamento lógico implementado

1. Cada sessão tem trava, operador, revisão e sinal de interrupção próprios. A Central de agentes na lista de perfis agrupa sessões do filtro atual por estado e permite acompanhar uma sem iniciar outra. Não exibe perfis bloqueados ou sem permissão de uso.
2. Limite experimental de duas sessões nativas iniciadas pela API por processo do Manager. Aberturas em andamento e sessões pausadas contam. A terceira recebe 429, sem fila nem execução posterior automática. Não é uma garantia de capacidade com lojas reais. Validar notificações sem conteúdo privado e recuperação de controle abandonado.

## 6. Aceite antes de atualizar — bloqueado até aprovação

### Evidências do laboratório em 18/12/2026

- Servidor: 180 testes aprovados nos conjuntos de sessão do agente, gerenciador do navegador, VNC, API e processos. O navegador foi simulado.
- Diário pela interface HTTP simulada: iniciou em 0%, manteve 0% durante a execução, registrou 50% após uma de duas etapas confirmadas, recuperou a próxima etapa e recusou revisão repetida com 409. Não prova a execução em site real.
- Verificação estática do TypeScript aprovada. O primeiro ensaio do Vitest não iniciou os processos a tempo. Não confundir com aceite visual.

### Ensaio isolado no Mac — base ebc2098

- Manager local com Chromium de teste, conta Teste-MacBook Pro, pasta vazia e chaveiro descartável. Perfil manual criado pela tela, iniciado pela API. Acompanhamento pela Central, resumo de 50% com resultado incerto, pausa, liberação e transferência confirmada pela tela. A consulta autenticada ao canal retornou 200 → 404 → 200 → 404. Sem prévia persistida no ensaio. Instância encerrada e pasta de dados removida.
- A conexão independente do cliente Playwright recebeu 403. Não há prova de reconexão do agente externo, nem de ausência de comandos repetidos por ele. Não desabilitar a autenticação para testar.
- Ensaio separado em Chromium offline com página fictícia, escala 2 e zoom CSS de 150%: foco, texto acentuado, rolagem, seleção entre abas do mesmo domínio e interrupção isolada. Com 2 e 5 perfis, apenas um visualizador, 20 segundos por cenário: 8,52 e 8,51 quadros/s; p95 de captura local de 17,7 e 17,8 ms; soma máxima amostrada de RSS dos navegadores e filhos de 560 e 1.333 MiB. RSS pode contar páginas compartilhadas mais de uma vez. Não mede tráfego HTTP, renderização do painel nem lojas reais. Manter fila desativada.
- Um perfil durante 900 s: 7.647 capturas JPEG em memória, 8,50 quadros/s, mediana de 15,7 ms e p95 de 18,0 ms por captura. RSS amostrada a cada 5 s: 297 MiB no início e 314 MiB ao final; pico observado de 314 MiB. CPU média amostrada de 11% na escala do ps. A variação de 17 MiB não permite descartar vazamento. Manter JPEG até medir o painel completo sob carga.
- Regressão: 216 testes selecionados do servidor e 555 do frontend. Shopify simulada: produto, canal e tema são relidos; políticas idênticas são preservadas e uma política divergente interrompe a tentativa. Validar esquema, permissões de leitura, normalização HTML e consistência eventual numa loja de desenvolvimento autorizada antes de liberar. Não houve publicação real.
- Reversão: encerrar apenas a instância de teste, descartar os perfis fictícios e voltar à base em outra cópia. Não copiar os diários experimentais para a instalação atual. Não publicar ou integrar sem aprovação.

### Laboratório de fila e controle abandonado

- Na compilação experimental, `VITE_LAB_FILA=1` mostra o laboratório em Perfis. O servidor exige `CLOCAP_LAB_FILA=1`, dados sob `.test-data` da cópia e a conta de teste do Mac. Não use esses indicadores no aplicativo instalado. O rascunho é versionado por usuário e contém objetivo, critério de resultado e condição de parada. Salvá-lo não inicia uma tarefa. Não escreva credenciais ou dados pessoais. O rascunho é descartado ao limpar o laboratório.
- A fila SQLite é um simulador local, sem execução de texto livre, sem serviços externos e sem abrir perfis reais. Cada tarefa tem dez passos, revisão e identificador único. São até dois trabalhos em paralelo, um por perfil fictício. Pausa e revisão bloqueiam os trabalhos seguintes do mesmo perfil. A retomada verifica o histórico. Na reabertura, tarefas em execução passam para revisão e não retomam sozinhas. Cancelamento não desfaz etapas anteriores. A fila não substitui o limite da API real.
- Teste rápido: `python -m scripts.resistencia_autonomia`. Use `--duas-horas` para o teste de duração. 100 trabalhos, 10 perfis lógicos, reenvios com o mesmo ID, 20 pausas e três reconstruções da fila no mesmo processo. Não mede consumo de dez navegadores, queda de rede real ou reinício do Mac.
- Ensaio de 18/12/2026 aprovado no simulador: o registro local `.test-data/duracao.log` terminou em `OK` no ciclo 600 (7.200 s). Foram 100 de 100 tarefas concluídas em 10 perfis fictícios, 20 pausas e pico de duas tarefas simultâneas. A fila já estava concluída na amostra de 1h44 e permaneceu estável até 2h. A conferência do SQLite em modo de leitura encontrou 1.000 pares únicos de tarefa e etapa, sem divergência de perfil. Não houve agente real, navegação ou operação em loja.
- No visualizador, após 60 segundos sem consulta do operador ao quadro nem interação manual, o controle passa para Aguardando você. É necessário assumir para conferir antes de liberar. A sessão não volta ao agente por tempo decorrido. Uma aba visível que continua consultando conta como presença; não há detecção de ausência física.
- Validação no Mac: painel com conta Pro de teste, rascunho salvo e relido após recarga, nenhuma tarefa criada pelo formulário; três demonstrações, pausa, ocupação da vaga, cancelamento, retomada e conclusão. A aprovação de um processo real exige definir o roteiro, suas permissões, a prova do resultado e o agente autorizado.

### Critérios finais

1. Repetir testes de API, navegador e interface. Na conta de teste Pro, usar páginas de demonstração e dados fictícios. Confirmar que ponteiro, foco e teclado do Mac ficam livres.
2. Testar interrupção e reconexão com o agente utilizado. Confirmar que ele não recupera o controle depois de Abrir perfil. Documentar limitações de abas e formulários não salvos.
3. Comparar a base experimental e a versão em uso. Preparar reversão, manter o aplicativo atual disponível e aguardar autorização explícita antes de distribuir, publicar no GitHub ou trocar o aplicativo.
