# Patches do Chromium próprio

Por enquanto não há nenhum: a receita compila o Chromium da versão fixada sem mudança.

Cada patch é um arquivo `NNNN-nome-curto.patch`, aplicado com `git apply` no `src` do Chromium, na ordem do nome. Gere-o no checkout, com o caminho a partir do `src`:

```bash
git -C <pasta do build>/src diff > scripts/chromium/patches/0001-nome-curto.patch
```

As regras para um patch entrar estão em [`../README.md`](../README.md#patches).
