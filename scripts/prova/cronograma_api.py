import sys
import time
from pathlib import Path

from aquecimento_api import chamar, conferir, subir

LOTE = "/api/aquecimento/lote"


def esperar_lote(porta):
    estado = {}
    for _ in range(120):
        _, estado = chamar(porta, "GET", LOTE)
        if estado.get("terminou"):
            return estado
        time.sleep(0.5)
    return estado


def cronograma(porta, perfil, tipo):
    return chamar(porta, "PUT", f"/api/profiles/{perfil}/aquecimento/cronograma", {"tipo": tipo})


def prova(repo, base, porta):
    base.mkdir(parents=True, exist_ok=True)
    processo = subir(repo, base, porta)
    (base / "pids.txt").write_text(str(processo.pid))
    try:
        _, fora = chamar(porta, "POST", "/api/profiles", {"name": "Proxy fora", "locale": "pt-BR", "proxy": "http://127.0.0.1:9"})
        _, solto = chamar(porta, "POST", "/api/profiles", {"name": "Sem cronograma", "locale": "pt-BR"})
        _, velho = chamar(porta, "POST", "/api/profiles", {"name": "Arquivado", "locale": "pt-BR", "proxy": "http://127.0.0.1:9"})

        _, estado = chamar(porta, "GET", f"/api/profiles/{fora['id']}/aquecimento")
        conferir("perfil novo na lista: sem cronograma", estado["cronograma"] is None, str(estado))
        st, recusa = cronograma(porta, fora["id"], "toda hora")
        conferir("cronograma que não existe: recusa 422", st == 422, str(recusa)[:80])
        st, recusa = cronograma(porta, "inexistente", "novo")
        conferir("perfil que não existe: recusa 404", st == 404, str(recusa))
        st, estado = cronograma(porta, fora["id"], "novo")
        conferir("perfil novo: guardado no perfil", st == 200 and estado["cronograma"] == "novo", str(estado)[:80])
        st, estado = cronograma(porta, fora["id"], "manter")
        conferir("manter aquecido: troca o cronograma", st == 200 and estado["cronograma"] == "manter", str(estado)[:80])
        cronograma(porta, velho["id"], "manter")
        chamar(porta, "POST", f"/api/profiles/{velho['id']}/archive")
        st, recusa = cronograma(porta, velho["id"], None)
        conferir("perfil arquivado: não muda o cronograma (409)", st == 409, str(recusa))

        _, antes = chamar(porta, "GET", LOTE)
        conferir("antes de reabrir o Manager não existe lote", antes["existe"] is False)

        processo.terminate()
        processo.wait(timeout=30)
        processo = subir(repo, base, porta)
        (base / "pids.txt").write_text(str(processo.pid))

        fim = esperar_lote(porta)
        itens = {item["perfil_id"]: item for item in fim.get("itens", [])}
        conferir("ao abrir o Manager, o cronograma do dia vira um lote", fim.get("existe") is True and fim.get("terminou") is True, str(fim)[:80])
        conferir("só o perfil com cronograma entra: sem cronograma e arquivado ficam de fora", list(itens) == [fora["id"]], str(list(itens)))
        item = itens.get(fora["id"], {})
        conferir("proxy fora: pulado pelo motivo proxy, e nada é forçado", item.get("estado") == "pulado" and item.get("motivo") == "proxy", item.get("mensagem", ""))
        _, marca = chamar(porta, "GET", f"/api/profiles/{fora['id']}/aquecimento")
        conferir("a marca não mudou e o cronograma continua", marca["marca"]["dias"] == 0 and marca["cronograma"] == "manter", str(marca)[:100])

        st, estado = cronograma(porta, fora["id"], None)
        conferir("Sem cronograma: tira o cronograma", st == 200 and estado["cronograma"] is None, str(estado)[:80])
        _, estado = chamar(porta, "GET", f"/api/profiles/{solto['id']}/aquecimento")
        conferir("o outro perfil nunca teve cronograma", estado["cronograma"] is None)

        sys.stdout.write("RESULTADO: tudo certo\n" if not conferir.falhou else "RESULTADO: FALHOU\n")
    finally:
        processo.terminate()
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])))
