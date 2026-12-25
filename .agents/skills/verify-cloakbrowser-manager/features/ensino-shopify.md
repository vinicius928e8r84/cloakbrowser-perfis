# Ensino da Shopify por etapa

Em Loja → Configurar loja, quatro ações: Manual, Ensinar ao agente, Com agente e Editar aprendizado.
Ensinar abre Processos → Shopify preservando as marcações. O ícone de informações abre o gravador da etapa.
Gravar processo → Parar gravação → Retomar gravação, Apagar gravação ou Salvar gravação.
Os passos são persistidos por perfil e etapa; salvar não conclui o processo. A exclusão pede confirmação.
A captura reconhece cliques do admin da Shopify; não captura vídeo nem textos digitados.

Verificação automatizada: `frontend/src/components/GravacaoShopify.test.tsx` cobre retomada, persistência e falha de salvamento; `backend/tests/test_ensino_shopify.py` cobre isolamento, revisão concorrente, exclusão e captura restrita.
Limite: estes testes usam a fronteira do navegador simulada. Não provam gravação em uma loja Shopify real autenticada.
