from __future__ import annotations

from pathlib import Path

from backend import database as db
from backend.tests import test_aquecimento as base
from backend.tests.test_aquecimento import SITES, Ambiente
from backend.tests.test_lote import LOTE, Portao, comecar, esperar_estado, esperar_fim, idp, lote_limpo

ambiente = base.ambiente
limpo = lote_limpo
ROTEIRO = Path(__file__).resolve().parents[2] / "scripts" / "prova" / "roteiros" / "105.md"
SEM_RESULTADO = ("nao_contou", "pulado", "erro", "pausado")


def rotulo_andando(estado: dict) -> str:
    total = estado["total"]
    return f"🔥 {min(estado['feitos'] + 1, total)} de {total} · {estado['atual']['nome']}"


def rotulo_do_fim(estado: dict) -> str:
    contaram = sum(1 for i in estado["itens"] if i["estado"] == "contou")
    return f"✓ Lote terminou · {contaram} de {estado['total']} contaram"


def test_o_passo_5_do_roteiro_espera_os_textos_que_o_lote_mostra(ambiente: Ambiente):
    ambiente.preparar("Mac A", SITES)
    nomes = ["Lote 1", "Lote 2", "Lote 3", "Proxy fora"]
    for n, nome in enumerate(nomes, start=1):
        db.create_profile(nome, 200 + n, profile_id=idp(n))
    db.update_profile(idp(4), proxy=base.PROXY)
    base.proxy_saindo_por(ambiente.mp, "BR", ok=False)
    nossos = {idp(n) for n in range(1, 5)}
    ids = [p["id"] for p in ambiente.client.get("/api/profiles").json() if p["id"] in nossos]
    portao = Portao(ambiente)

    comecar(ambiente, ids)
    assert portao.segurou.wait(15)
    meio = esperar_estado(ambiente, lambda e: e["atual"] is not None)
    ambiente.client.post(f"{LOTE}/parar-depois")
    portao.aberto.set()
    primeiro = esperar_fim(ambiente)
    comecar(ambiente, [i["perfil_id"] for i in primeiro["itens"] if i["estado"] in SEM_RESULTADO])
    segundo = esperar_fim(ambiente)

    roteiro = ROTEIRO.read_text(encoding="utf-8")
    assert f'"{rotulo_andando(meio)} · site N de M"' in roteiro
    assert f'"{rotulo_do_fim(segundo)}"' in roteiro
