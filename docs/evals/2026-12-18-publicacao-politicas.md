# Políticas digitais — 18/12/2026

Escopo: publicação pelo app da loja, após confirmar Publicar loja. A API GraphQL da Shopify documenta `shopPolicyUpdate`, `ShopPolicyInput` (`type`, `body`) e a permissão `write_legal_policies`. Referências consultadas: documentação Shopify Admin GraphQL de `shopPolicyUpdate`, `ShopPolicyType` e `ShopPolicyInput`.

## Verificação local

Gerador e validador instalados de criar-loja-payments, dados comerciais fictícios, catálogo de oito produtos, aberturas simuladas. Cada caso deveria validar as cinco páginas e produzir cinco solicitações para o cliente Shopify simulado.

- EUA, USD: 1, 2, 12, 24 e 48 horas — 5/5 casos passaram.
- Reino Unido, GBP: 1, 2, 12, 24 e 48 horas — 5/5 casos passaram.
- Total: 50 solicitações simuladas. Não houve publicação real.

Os testes automatizados também verificam rejeição de mercado ambíguo ou incompatível, falta de página, reprovação no validador, permissão ausente e resposta sem confirmação. Falhas podem deixar parte das políticas publicada. Retomar envia novamente as cinco páginas.

## Pendente antes da implantação

Validar em loja de desenvolvimento autorizada a permissão do app, a resposta e a leitura posterior das cinco páginas, inclusive privacidade automática, formatação e limites da Shopify. Medir latência e confirmar o comportamento de nova tentativa. Não foram avaliados tráfego de produção ou adequação jurídica dos textos.
