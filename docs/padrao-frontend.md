# Padrão aprovado do frontend

A referência visual aprovada é a versão web do commit `5b26626`. Para consultar os modelos no painel, abra **Opções da conta → Índice de telas → Componentes**. O [Guia visual](../frontend/src/components/GuiaVisual.tsx) reúne os exemplos interativos e as escalas de tipografia, cores e espaçamento. Os links abaixo acompanham o código desta branch, inclusive quando a prévia local estiver desligada.

| Ao criar | Consulte e reutilize | Comportamento de referência |
| --- | --- | --- |
| Páginas, cabeçalhos, campos e botões | [Tema](../frontend/src/lib/temaClocap.ts), [medidas](../frontend/src/styles/medidas.css) e [Guia visual](../frontend/src/components/GuiaVisual.tsx) | Use as cores dos temas claro e escuro, a hierarquia de títulos, o azul de ação principal e ícones de linha do painel. |
| Campos com ações | [CampoComAcoes](../frontend/src/components/CampoComAcoes.tsx) e [aplicativos da Shopify](../frontend/src/components/CamposDeLogin.tsx) | Mantenha copiar e mostrar ou ocultar dentro do campo, com espaço para o texto. Após copiar, mostre a confirmação por três segundos. |
| Busca, datas e filtros | [CampoBusca](../frontend/src/components/CampoBusca.tsx), [CampoData](../frontend/src/components/CampoData.tsx) e [Segmentado](../frontend/src/components/Segmentado.tsx) | Preserve os mesmos controles na página e dentro dos formulários. |
| Menus, seletores e conteúdo recolhível | [MenuDeAcoes](../frontend/src/components/MenuDeAcoes.tsx), [abrirAbaixo](../frontend/src/lib/abrirAbaixo.ts), [seletores](../frontend/src/lib/listasSuspensas.ts) e [expansões](../frontend/src/lib/expansoes.ts) | Os painéis flutuantes abrem abaixo do controle e permitem rolagem interna quando necessário. Mantenha acessíveis a última opção e o botão que abriu o painel. |
| Formulários e confirmações em janela | [ModalDoPainel](../frontend/src/components/ModalDoPainel.tsx), [medidas dos modais](../frontend/src/styles/medidasModais.css) e [exemplo de formulário](../frontend/src/components/FormularioDeTarefa.tsx) | Larguras máximas de 440, 540 ou 680 px conforme o conteúdo. Título à esquerda, Fechar no alto à direita e Cancelar antes da ação principal no rodapé. |
| Listas e tabelas | [Estilos de listas](../frontend/src/styles/listas.css) e [tabela de receitas](../frontend/src/components/TabelaReceitas.tsx) | Cabeçalho de referência de 36 px com fonte de 13 px. Linhas de pelo menos 48 px, texto à esquerda, números à direita e menu de ações na extremidade direita. |
| Lista de perfis | [ListaDaHome](../frontend/src/components/ListaDaHome.tsx), [LinhaDaHome](../frontend/src/components/LinhaDaHome.tsx) e [estilos da lista de perfis](../frontend/src/styles/listasPerfil.css) | As linhas de dados de Perfis têm altura mínima de **80 px**. O nome usa 15 px e o símbolo de play usa 17 px dentro do botão de 34 px. Use verde no play, vermelho no botão de desligar e azul no robô da automação. Preserve o espaço para nome, informação secundária e ações. |
| Preferências com descrição e estado | [Cartão de atualização](../frontend/src/components/CartaoDeAtualizacao.tsx), em **Software → Sistema** e na prévia de atualização. | Aplique a borda externa do cartão, o recuo de 20 px no computador e 16 px no celular e o espaço de 16 px entre controle, estados e ações. |
| Pastas, arquivos e processos | [Ações de pasta](../frontend/src/components/AcoesDaPasta.tsx), [ações de anexo](../frontend/src/components/AcoesDoAnexo.tsx), [arquivos](../frontend/src/styles/arquivos.css) e [processos](../frontend/src/components/ProcessosDoPerfil.tsx) | Siga os modelos existentes para navegar na hierarquia e atuar sobre o item selecionado. |

## Acesso web e compartilhamento

No [portal de clientes](../frontend/portal/main.tsx), consulte [Meu perfil](../frontend/portal/MeuPerfil.tsx) para o seletor de conexão e [o diálogo do portal](../frontend/portal/Dialogo.tsx) para o comportamento de teclado. O portal tem autenticação própria e verifica as permissões da conta.

Na prévia do Manager, abra **Configurações → Software**. Use a [visão da conta](../frontend/previa-compartilhamento/Compartilhamento.tsx) e a [visão administrativa](../frontend/previa-compartilhamento/Administracao.tsx) como referências para conteúdo condicionado ao papel. A prévia usa sessões reais de teste e simula operações de infraestrutura. Os [passos de validação](../frontend/previa-compartilhamento/README.md) incluem os dois temas, teclado e acesso restrito.

Ao integrar uma funcionalidade, confira a tela pelo seu caminho normal no site de teste. Verifique os dois temas, as larguras de computador e celular, títulos longos, foco pelo teclado e as ações que abrem e fecham painéis. Registre no guia os novos exemplos reutilizáveis.

Para qualquer seção de processo, reutilize `SecaoDoProcesso`: título, contador, barra de progresso e seta, inicialmente recolhida. Usado em Usuário, Login e Shopify na aba Processos. As etapas de Shopify Checkout Info só aparecem para a combinação Shopify + Infoproduto + Checkout; a marcação manual é salva por perfil e por tipo de processo.

O checklist Shopify é organizado em fases com contagem própria. Cada etapa mostra estado, origem e data; a marcação é salva imediatamente em perfis existentes e a atualização por API/agente é consultada a cada três segundos. Contrato em [processos-checkout-info.md](processos-checkout-info.md).
