import re
from dataclasses import dataclass, field

from scripts.freios.registro_da_pr import FRASE, SECAO_DA_PROVA, marca_de_prova_parcial
from scripts.freios.registro_texto import fim_da_secao, indice_da_secao, linhas_do_corpo

LINHA = re.compile(r"^(OK|FALHOU|FORA)\s+(?:\[#(\d+)\]\s*)?(.*?)\s*$")
FIM = re.compile(r"^RESULTADO:", re.M)
ANTERIOR = "### Prova anterior neste head"
PASSOU = "passou"
FALHOU = "falhou"
PROXIMO = "próximo lote"


@dataclass
class Saida:
    terminou: bool
    comum: list = field(default_factory=list)
    por_pr: dict = field(default_factory=dict)

    def da_pr(self, numero):
        return self.por_pr.get(int(numero), [])


def ler_saida(texto):
    saida = Saida(terminou=bool(FIM.search(texto or "")))
    for linha in (texto or "").splitlines():
        achada = LINHA.match(linha.strip())
        if not achada:
            continue
        marca, numero, rotulo = achada.groups()
        destino = saida.por_pr.setdefault(int(numero), []) if numero else saida.comum
        destino.append((marca, rotulo))
    return saida


def primeira(itens, marca):
    return next((rotulo for m, rotulo in itens if m == marca), None)


def decidir(numero, testes, saida):
    if testes and not testes["ok"]:
        return FALHOU, f"os testes da PR falharam no lote: {testes['resumo']}"
    if not saida.terminou:
        return FALHOU, "a prova do lote parou antes do fim (sem a linha RESULTADO)"
    comum = primeira(saida.comum, "FALHOU")
    if comum:
        return FALHOU, f"a parte comum da prova falhou: {comum}"
    itens = saida.da_pr(numero)
    falha = primeira(itens, "FALHOU")
    if falha:
        return FALHOU, f"a prova do lote falhou em: {falha}"
    if not primeira(itens, "OK"):
        return FALHOU, "a prova do lote não cobre esta PR (nenhuma linha OK com o número dela)"
    return PASSOU, "o trecho dela na prova do lote passou"


def exigir_a_parte_de_fora(item, saida, anterior):
    fora = [rotulo for marca, rotulo in saida.da_pr(item["pr"]) if marca == "FORA"]
    if item["resultado"] != PASSOU or not fora:
        return
    if anterior is None or marca_de_prova_parcial(anterior):
        motivo = f"o trecho do lote passou, mas falta neste head a prova da parte de fora: {'; '.join(fora)}"
        item.update(resultado=FALHOU, motivo=motivo)


def prova_anterior(corpo, head):
    linhas = linhas_do_corpo(corpo)
    inicio = indice_da_secao(linhas, SECAO_DA_PROVA)
    if inicio is None:
        return None
    cruas = re.split(r"\r?\n", corpo or "")[inicio + 1 : fim_da_secao(linhas, inicio)]
    if head not in "\n".join(cruas):
        return None
    if ANTERIOR in [c.strip() for c in cruas]:
        texto = "\n".join(cruas[[c.strip() for c in cruas].index(ANTERIOR) + 1 :])
    elif any(c.startswith("Lote:") for c in cruas):
        return None
    else:
        texto = "\n".join(c for c in cruas if c.strip() != FRASE and not c.strip().lower().startswith("head:"))
    return texto.strip() or None


def tabela(prs):
    linhas = ["| PR | head | passou/falhou | motivo |", "| --- | --- | --- | --- |"]
    for item in prs:
        motivo = item["motivo"].replace("|", "/")
        linhas.append(f"| #{item['pr']} | `{item['head']}` | {item['resultado']} | {motivo} |")
    return "\n".join(linhas)


def tabela_da_nota(prs):
    linhas = ["| PR | head no lote | resultado |", "| --- | --- | --- |"]
    linhas += [f"| #{item['pr']} | `{item['head']}` | {item['resultado']} |" for item in prs]
    return "\n".join(linhas)


def lista(itens):
    return [f"- {marca} {rotulo}" for marca, rotulo in itens if marca != "FORA"]


def montar_nota(item, lote, saida, anterior):
    linhas = []
    if item["resultado"] != PASSOU:
        linhas += [f"Motivo: {item['motivo']}", ""]
    linhas += [
        f"Prova em lote com `{lote['comando']}`, numa árvore só: `origin/main` em `{lote['base']}` "
        "com o head exato de cada PR mesclado por cima.",
        f"Lote: {lote['lote']} (ramo `{lote['ramo']}`)",
        "",
        tabela_da_nota(lote["prs"]),
        "",
    ]
    if item.get("testes"):
        linhas += [f"Testes da PR no lote: `{item['testes']['comando']}` → {item['testes']['resumo']}", ""]
    linhas += ["O que a prova do lote conferiu para esta PR:", *lista(saida.da_pr(item["pr"])), ""]
    linhas += ["Parte comum da prova:", *lista(saida.comum), ""]
    fora = [rotulo for marca, rotulo in saida.da_pr(item["pr"]) if marca == "FORA"]
    if fora:
        linhas += ["Fora deste lote:", *[f"- {rotulo}" for rotulo in fora], ""]
    if anterior and (item["resultado"] != PASSOU or not marca_de_prova_parcial(anterior)):
        linhas += [ANTERIOR, "", anterior, ""]
    return "\n".join(linhas).rstrip() + "\n"
