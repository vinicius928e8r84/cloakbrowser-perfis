import sys
import time
from pathlib import Path

from aquecimento_api import chamar, conferir, subir

LOTE = "/api/aquecimento/lote"


def esperar_fim(porta):
    for _ in range(120):
        _, estado = chamar(porta, "GET", LOTE)
        if estado.get("terminou"):
            return estado
        time.sleep(0.5)
    return estado


def prova(repo, base, porta):
    base.mkdir(parents=True, exist_ok=True)
    processo = subir(repo, base, porta)
    (base / "pids.txt").write_text(str(processo.pid))
    try:
        _, sem_proxy = chamar(porta, "POST", "/api/profiles", {"name": "Sem aquecer", "locale": "pt-BR"})
        _, fora = chamar(porta, "POST", "/api/profiles", {"name": "Proxy fora", "locale": "pt-BR", "proxy": "http://127.0.0.1:9"})
        _, velho = chamar(porta, "POST", "/api/profiles", {"name": "Arquivado", "locale": "pt-BR"})
        chamar(porta, "POST", f"/api/profiles/{velho['id']}/archive")

        _, estado = chamar(porta, "GET", LOTE)
        conferir("sem lote: nada existe nem anda", estado["existe"] is False and estado["ativo"] is False)

        st, recusa = chamar(porta, "POST", LOTE, {"perfis": []})
        conferir("lote vazio: recusa 400", st == 400, str(recusa))
        st, recusa = chamar(porta, "POST", LOTE, {"perfis": ["inexistente"]})
        conferir("perfil que não existe: recusa 404", st == 404, str(recusa))
        st, recusa = chamar(porta, "POST", LOTE, {"perfis": [velho["id"]]})
        conferir("perfil arquivado: recusa 409", st == 409, str(recusa))

        _, frios = chamar(porta, "GET", "/api/aquecimento/frios?dias=7")
        conferir("não aquecidos há 7 dias: os dois ativos, sem o arquivado", sorted(frios["perfis"]) == sorted([sem_proxy["id"], fora["id"]]), str(frios))

        st, estado = chamar(porta, "POST", LOTE, {"perfis": [fora["id"]]})
        conferir("lote com o proxy fora: começa", st == 200 and estado["total"] == 1, str(estado)[:80])
        fim = esperar_fim(porta)
        item = fim["itens"][0]
        conferir("proxy fora: pulado pelo motivo proxy, sem forçar nada", item["estado"] == "pulado" and item["motivo"] == "proxy", item["mensagem"])
        conferir("resumo no fim", "Lote terminou" in (fim["resumo"] or ""), str(fim["resumo"]))
        _, marca = chamar(porta, "GET", f"/api/profiles/{fora['id']}/aquecimento")
        conferir("a marca do perfil não mudou", marca["marca"]["dias"] == 0 and marca["andamento"] is None)

        st, de_novo = chamar(porta, "POST", LOTE, {"perfis": [fora["id"]]})
        conferir("aquecer de novo: um lote novo começa", st == 200 and de_novo["total"] == 1)
        esperar_fim(porta)

        _, falhas = chamar(porta, "GET", "/api/aquecimento/falhas")
        conferir("nenhum site com aviso ainda", falhas == {"sites": {}}, str(falhas))

        sys.stdout.write("RESULTADO: tudo certo\n" if not conferir.falhou else "RESULTADO: FALHOU\n")
    finally:
        processo.terminate()
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])))
