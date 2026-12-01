from __future__ import annotations

from collections.abc import Iterable

GOSTOS = "gostos_nao_descobertos"
SEM_CIDADE = "sem_busca_com_cidade"
TITULO_DOS_GOSTOS = "gostos não descobertos"
TITULO_SEM_CIDADE = "sem busca com cidade"
MOTIVO_SEM_CIDADE = "a cidade da pessoa não é a da saída do proxy"


def _perfil(item) -> dict:
    return {"perfil_id": item.perfil_id, "nome": item.nome}


def agrupar(itens: Iterable) -> list[dict]:
    itens = list(itens)
    grupos = []
    motivos = dict.fromkeys(i.notas.get(GOSTOS) for i in itens if i.notas.get(GOSTOS))
    for motivo in motivos:
        perfis = [_perfil(i) for i in itens if i.notas.get(GOSTOS) == motivo]
        grupos.append({"tipo": GOSTOS, "titulo": f"{TITULO_DOS_GOSTOS}: {motivo}", "perfis": perfis})
    sem_cidade = [_perfil(i) for i in itens if i.notas.get(SEM_CIDADE)]
    if sem_cidade:
        grupos.append({"tipo": SEM_CIDADE, "titulo": f"{TITULO_SEM_CIDADE}: {MOTIVO_SEM_CIDADE}", "perfis": sem_cidade})
    return grupos
