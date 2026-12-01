import sys
from pathlib import Path

from listas_api import URL, chamar, conferir, lista, preparar_mac, subir, versoes_no_servidor

VERSOES = URL + "/versoes"


def voltar(porta, numero, versao_da_tela):
    return chamar(porta, "POST", f"{VERSOES}/{numero}/voltar", {"versao": versao_da_tela})


def nomes(achadas):
    return [v["versao"] for v in achadas["versoes"]]


def prova(repo, base, porta_a, porta_b):
    (base / "servidor").mkdir(parents=True, exist_ok=True)
    pa = subir(repo, base, "Mac A", porta_a)
    pb = subir(repo, base, "Mac B", porta_b)
    (base / "pids.txt").write_text(f"{pa.pid}\n{pb.pid}")
    try:
        preparar_mac(porta_a, "Mac A")
        preparar_mac(porta_b, "Mac B")
        chamar(porta_a, "GET", URL)
        chamar(porta_a, "PUT", URL, {"versao": 1, "listas": lista(["uol.com.br"])})
        chamar(porta_b, "GET", URL)
        chamar(porta_b, "PUT", URL, {"versao": 2, "listas": lista(["uol.com.br", "bbc.com/news"])})

        st, achadas = chamar(porta_a, "GET", VERSOES)
        conferir("A vê as versões da mais nova para a mais velha", st == 200 and nomes(achadas) == [3, 2, 1], str(nomes(achadas)))
        v3, v2, v1 = achadas["versoes"]
        conferir("cada uma diz o Mac e marca a atual", [v["mac"] for v in achadas["versoes"]] == ["Mac B", "Mac A", "Mac A"] and v3["atual"] and not v2["atual"])
        conferir("a versão 3 mostra + bbc.com/news", [(m["sinal"], m["texto"]) for m in v3["mudancas"]] == [("+", "bbc.com/news")])
        conferir("a versão 2 mostra + uol.com.br e a 1 é a primeira", ("+", "uol.com.br") in [(m["sinal"], m["texto"]) for m in v2["mudancas"]] and v1["primeira"])

        st, ja = voltar(porta_a, 3, 3)
        conferir("voltar à atual é recusado", st == 400 and "já é a versão atual" in ja["detail"], ja.get("detail", ""))
        st, nao = voltar(porta_a, 9, 3)
        conferir("voltar a uma versão que não existe é recusado", st == 404, nao.get("detail", ""))
        st, velha = voltar(porta_a, 1, 2)
        conferir("voltar com a tela velha é recusado", st == 409 and "Mac B mudou as listas às" in velha["detail"], velha.get("detail", ""))
        conferir("nada foi gravado até aqui", versoes_no_servidor(base) == ["v000001", "v000002", "v000003"])

        st, nova = voltar(porta_a, 2, 3)
        conferir("voltar à versão 2 grava a versão 4 igual", st == 200 and nova["versao"] == 4 and nova["listas"] == lista(["uol.com.br"]), str(nova)[:80])
        conferir("nenhuma versão sumiu", versoes_no_servidor(base) == ["v000001", "v000002", "v000003", "v000004"])
        _, vista_b = chamar(porta_b, "GET", URL)
        conferir("B vê a versão 4 na conferência seguinte", vista_b["versao"] == 4 and vista_b["listas"] == lista(["uol.com.br"]))
        _, depois = chamar(porta_a, "GET", VERSOES)
        conferir("a lista agora tem 4, com a 4 atual e a 3 ainda lá", nomes(depois) == [4, 3, 2, 1] and depois["versoes"][0]["atual"])

        (base / "fora-do-ar").write_text("")
        st, sem = chamar(porta_a, "GET", VERSOES)
        conferir("sem servidor: as versões não aparecem e diz o porquê", st == 502 and "Não consegui falar com o servidor" in sem["detail"], sem.get("detail", ""))
        st, nao_voltou = voltar(porta_a, 1, 4)
        conferir("sem servidor: voltar é recusado", st == 502, nao_voltou.get("detail", ""))
        (base / "fora-do-ar").unlink()
        conferir("o servidor voltou com as quatro versões", versoes_no_servidor(base) == ["v000001", "v000002", "v000003", "v000004"])
    finally:
        for processo in (pa, pb):
            processo.terminate()
            processo.wait(timeout=30)
    conferir("os dois Managers pararam", pa.poll() is not None and pb.poll() is not None)
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4])))
