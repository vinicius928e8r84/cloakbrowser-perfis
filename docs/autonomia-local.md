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

1. Manter a cópia sem remotos, com ambiente Python próprio. Usar bibliotecas já instaladas apenas para leitura. Guardar dados de testes em `.test-data` fora do controle de versão.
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

1. A ação `conferir` compara origem HTTPS, papel e rótulo exatos. Distingue visível, ausente, ambíguo, não confirmado e origem divergente. Ambiguidade ou origem divergente interrompe a automação e indica Aguardando você. Também existe a ação `aguardando`.
2. Pendente: adotar o contrato nos roteiros. Confirmar autorização, conta, loja, campo e valor anterior. Não salvar se houver dúvidas ou se o valor já estiver certo. Autenticação fica com o titular na janela local.
3. Vincular prova de resultado a cada roteiro, reler o estado salvo e impedir gravação duplicada. Um elemento visível não comprova identidade ou persistência.

## 4. Memória e retomada — histórico parcial

1. O painel consulta etapas já persistidas da loja e mostra a última marcada como concluída. Não confundir com progresso da execução atual.
2. Pendente: separar por tarefa e versão do roteiro. Registrar identificadores, horários, estado e confirmação sem conteúdo privado. Definir etapas obrigatórias antes de calcular percentuais.
3. Após reconectar, conferir contexto e última etapa comprovada. Em resultado incerto, consultar antes de repetir. Testar reinício, falta de rede e edição manual concorrente.

## 5. Paralelismo e alertas — isolamento lógico implementado

1. Cada sessão tem trava, operador, revisão e sinal de interrupção próprios. A lista indica controle temporário e espera pelo titular.
2. Pendente: medir 1, 2 e 5 perfis descartáveis, confirmar que uma pausa não afeta outro perfil e definir limite de concorrência e fila. Validar notificações sem conteúdo privado e recuperação de controle abandonado.

## 6. Aceite antes de atualizar — bloqueado até aprovação

1. Repetir testes de API, navegador e interface. Na conta de teste Pro, usar páginas de demonstração e dados fictícios. Confirmar que ponteiro, foco e teclado do Mac ficam livres.
2. Testar interrupção e reconexão com o agente utilizado. Confirmar que ele não recupera o controle depois de Abrir perfil. Documentar limitações de abas e formulários não salvos.
3. Comparar a base experimental e a versão em uso. Preparar reversão, manter o aplicativo atual disponível e aguardar autorização explícita antes de distribuir, publicar no GitHub ou trocar o aplicativo.
