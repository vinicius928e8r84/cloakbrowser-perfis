# Guia do sócio: da branch à main

A `main` só recebe PR, mesclada pelo botão do GitHub (merge commit). Você pode abrir e mesclar a sua própria PR, **desde que** ela passe pela mesma porta de todo mundo: não há atalho nem exceção.

## O caminho, em 6 passos

1. **Branch e commit.** Trabalhe numa branch (`git switch -c minha-mudanca`) e faça commit. O gancho local roda os freios; se reprovar, leia a mensagem e arrume.
2. **Abra a PR contra a `main`** com o modelo que o GitHub preenche. Preencha:
   - `Atenção: BAIXA`, `MÉDIA` ou `ALTA` (sozinho na linha). Mexeu em `.github/`, `scripts/freios/`, `AGENTS.md`, `CLAUDE.md` ou nos arquivos de perfil, banco, trava e lançador do navegador? É `ALTA`.
   - `Categoria: <valor>` (um de `scripts/freios/categorias.json`).
   - Uma linha `Closes <URL da issue>`, `Parte de <URL da issue>` ou `Sem issue`.
3. **Peça a revisão independente.** Outra pessoa (ou agente) que **não** escreveu a mudança nem abriu a PR lê o diff e, estando tudo certo, registra:
   ```bash
   python -m scripts.freios.registrar_na_pr revisao --pr <número> --head <SHA inteiro> --autor <quem escreveu> --revisor <quem revisou> --risco baixa|media|alta --publicar
   ```
   O `--head` é o `git rev-parse HEAD` da branch. **Commit novo muda o head: a revisão vale só para o head exato**, tem de ser refeita.
4. **Se a atenção é `ALTA`, prove de verdade.** Rode a mudança de verdade (não só os testes), escreva o que rodou e o que apareceu num arquivo e publique:
   ```bash
   python -m scripts.freios.registrar_na_pr prova --pr <número> --head <SHA> --cobertura total --nota <arquivo> --publicar
   ```
   Se algo ficou sem provar, diga: não escreva `PROVADO 100% REAL` nesse caso.
5. **Espere os dois checks verdes**: `Freios` e `Registro da PR`. Eles são publicados pelo App da porta, que roda o código da `main` na VPS, em até 1 minuto depois de cada mudança na PR. Para ensaiar antes de publicar, rode os mesmos comandos acima sem `--publicar`: eles mostram o que o check diria.
6. **Mesclar** com o botão *Merge pull request* (merge commit). Sem os dois checks verdes o botão não libera, e ninguém tem como pular isso, nem o dono.

## Se algo ficar vermelho ou parado

- **`Freios` vermelho:** abra o check, leia o resumo (cada linha `✗` diz o arquivo e a regra). Arrume, faça commit, e **refaça a revisão** no head novo.
- **`Registro da PR` vermelho:** o resumo lista o que falta (atenção, categoria, issue, revisão no head atual, prova). Quase sempre é a revisão de um head velho.
- **Check "esperando" por mais de 5 minutos:** o serviço pode estar parado. Avise o dono; não tente contornar. Um check com o nome certo publicado por outro caminho não vale: o ruleset só aceita o do App da porta.
- **Mexeu em `.github/`, `scripts/freios/`, `AGENTS.md`, `CLAUDE.md`** (ou outros do `CODEOWNERS`): são do dono. A PR segue a mesma regra, mas avise o dono antes.
- Nunca altere os rulesets, nem force push na `main`, nem use o PC de ninguém para isso.
