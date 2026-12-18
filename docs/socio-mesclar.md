# Sócio mesclando a própria PR

O sócio (Aquiles) abre, revisa com os próprios agentes e mescla as próprias PRs. A porta é a mesma do dono, e nenhum passo depende de outra pessoa, **exceto** nos caminhos do dono (abaixo). Este arquivo complementa o [guia do sócio](./guia-do-socio-pr.md).

## O fluxo

1. **Abra a PR** contra a `main` com `Atenção:`, `Categoria:` e `Closes <URL>`, `Parte de <URL>` ou `Sem issue` (modelo em `.github/PULL_REQUEST_TEMPLATE.md`).
2. **Um agente revisa** com a skill `revisar-pr` numa sessão **diferente** da que escreveu a mudança. Ela baixa a PR, reconfere os mutantes (`python -m scripts.porteiro.mutantes_da_revisao conferir ...`) e produz o registro estruturado.
3. **Publique da sua conta**:
   ```bash
   python -m scripts.freios.registrar_na_pr revisao --pr <número> --head <SHA inteiro> --autor <sessão que escreveu> --revisor <sessão que revisou> --risco baixa|media|alta --publicar
   ```
   A conta que posta **pode ser a do autor da PR**. A independência vem do conteúdo, que o check reconfere: head exato, as regras todas respondidas, mutantes que de fato morrem, testes citados que existem e `Autor` diferente de `Revisor`. Um registro preguiçoso ou inventado reprova.
4. **Prova como quem usa o app.** Se a PR mexe em `backend/`, `frontend/` ou nas skills de verificação, a `Verificação` (ubuntu, windows e macos) e a `Trava entre Macs (TLA+)` têm de estar verdes **no head exato**, e a regra R15 do registro tem de ser `ok` (não vale `nao_se_aplica`).
5. **Espere os checks**: `Freios`, `Registro da PR` e, quando pedido acima, `Qualidade dos testes` e `Verificação`.
6. **Mesclar** com *Merge pull request*.

## PR de atenção ALTA

Além do acima, a PR precisa da seção **Prova real**, com o que foi rodado e o que apareceu:

```bash
python -m scripts.freios.registrar_na_pr prova --pr <número> --head <SHA> --cobertura total --nota <arquivo> --publicar
```

Se algo ficou sem provar, diga em `Prova que falta:` e não use `PROVADO 100% REAL`.

## O que só o dono mescla

PR de quem não é da casa que mexe em `.github/`, `.githooks/`, `.agents/`, `scripts/freios/`, `scripts/porteiro/`, `AGENTS.md`, `CLAUDE.md`, `packaging/` ou `backend/requirements.txt` (os padrões do `.github/CODEOWNERS`) só passa no `Registro da PR` com um registro de revisão **postado pela conta do dono**. Registro de outra conta nesses caminhos é ignorado, com a mensagem dizendo isso. Todo o resto o sócio faz sozinho.

Consequência: o sócio **não consegue alterar os workflows (`.github/`) nem as skills (`.agents/`) que rodam a própria prova**. Mudar o que prova a sua PR é mudança do dono.

## Como a prova é verificada

- O `Registro da PR` só aceita `Qualidade dos testes` e `Verificação` que sejam **check-runs criados pelo GitHub Actions** (app 15368) para o **head exato**. Status de commit, check-run de outro app ou de um head antigo não valem, porque quem tem escrita pode postar esses pela API.
- Os testes citados nos mutantes do registro têm de existir no head.
- Checks vermelhos, ausentes ou ainda rodando reprovam.

## O teste da #183 com a sua primeira PR

Abra uma PR pequena e de atenção BAIXA que **não** mexa nos caminhos do dono, revise com um agente, publique o registro da sua própria conta e confira:

1. O `Registro da PR` fica verde sem a conta do dono ter feito nada.
2. O botão *Merge* libera e você mescla.
3. Para ver a trava: com a mesma PR, tente com um registro cujo `Revisor` seja igual ao `Autor`, ou com o head antigo. O check deve reprovar dizendo o motivo.

Se algum passo falhar, comente na issue #183 com o resumo do check.
