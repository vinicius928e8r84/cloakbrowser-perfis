# Acompanhamento de Shopify Checkout Info na prévia web

Em Processos → Login, Outlook aparece quando há e-mail cadastrado. A etapa “Cadastrar e-mail de recuperação no Outlook” só aparece e conta no progresso se o campo E-mail de recuperação em Logins → Outlook do perfil aberto estiver preenchido. Informar o endereço no perfil não conclui a etapa: o titular deve cadastrá-lo no Outlook. Login Shopify aparece para loja Shopify, abertura da configuração ou e-mail Shopify cadastrado. Verificar email e 2FA continuam com os identificadores originais e são pré-requisitos de configuração, mas contam apenas em Login. Os novos itens são marcações de acompanhamento, não comandos de autenticação.

Instrução de encerramento para o agente, sem item no checklist: manter o perfil aberto com a caixa de entrada do Outlook em uma aba e a página inicial da Shopify na aba ativa após o login autorizado. Encerrar a tarefa de login nesse ponto, sem escolher plano, comprar, configurar ou gerar a loja. Se a página inicial exigir um plano ou outra intervenção, parar e avisar o titular.

As 25 etapas da loja ficam agrupadas em dois processos, com contagens separadas:

- **Configurar loja** (20 etapas): Contas e segurança, Configuração da loja, Aplicativos, Checkout e pagamentos, Domínio e comunicação e Traqueamento (Pixel e Webhook).
- **Gerar loja** (5 etapas): Marca e catálogo (Marca, Imagens, Tema e Produtos) e Políticas.

Cada etapa aceita os estados `pendente`, `aguardando`, `em_andamento`, `concluido` e `erro`. O total e os contadores das fases contam somente as concluídas.

A marcação manual de um perfil salvo é persistida imediatamente. O painel consulta atualizações a cada três segundos e mostra origem e data. Antes de criar o perfil, as marcações seguem no rascunho e são salvas com ele. Os registros de execução ficam separados dos demais campos para um formulário antigo não apagar o progresso da automação. Cada alteração modifica somente a etapa indicada; a última atualização dessa etapa prevalece.

## Integração do app e do agente

Com sessão autenticada: `GET` ou `PATCH /api/profiles/{profile_id}/processos`.

Com o token Pro já usado pela Cloud API: `GET` ou `PATCH /cloud-api/v1/perfis/{id}/processos`. Acesso limitado aos perfis visíveis/editáveis da conta do token. Não é necessário gerar outra credencial para esse recurso.

Exemplo de corpo de atualização:

```json
{"etapa":"marca","estado":"concluido","origem":"agente"}
```

Origens aceitas: `manual`, `api`, `agente`. O processo atual é `shopify_checkout_info`; as chaves das etapas estão em `frontend/src/lib/processosDoPerfil.ts` e são validadas em `backend/processos_perfil.py`. O app ou agente envia `em_andamento` antes de executar, `concluido` depois de conferir o resultado e `erro` se falhar. Iniciar um trabalho não conclui sua etapa.

A automação existente informa o progresso de conta Shopify, verificação de email, 2FA, geração da marca, geração de imagens, envio dos produtos e envio do tema em rascunho. Gerar conteúdo ou enviar tema em rascunho não significa publicar a loja nem concluir checkout, payments ou outras configurações. As etapas restantes aguardam marcação manual ou um evento explícito do app/agente. O passo que reúne os apps Loja online e clocap só deve ser concluído quando ambos estiverem prontos.

Nenhuma operação real da Shopify é iniciada pelo acompanhamento. A validação da prévia usa eventos de teste, sem executar serviços pagos ou alterar lojas externas.

Todas as oito fases e os grupos App de desenvolvedor e Domínio usam SecaoDoProcesso, inicialmente recolhidos, com contador e barra. App de desenvolvedor contém Loja online e clocap; Domínio contém Dynadot, Cloudflare e Trocar domínio. Os contadores somam as etapas finais, sem contar os cabeçalhos.
