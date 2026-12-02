import json
import sys
from pathlib import Path

from reenvio_api import abrir, arvore, chamar, conferir, esperar, fechar, pendentes, preparar_mac, subir, trava_no_servidor


def perfis(porta):
    return {p["name"]: p for p in chamar(porta, "GET", "/api/profiles")[1]}


def versoes_no_servidor(base):
    return sorted(c.name for c in base.joinpath("servidor").rglob("*") if c.is_file() and c.parent.name == "snapshots")


def prova(repo, base, porta_a, porta_b):
    (base / "servidor").mkdir(parents=True, exist_ok=True)
    pa = subir(repo, base, "Mac A", porta_a)
    processos = [pa]
    (base / "pids.txt").write_text(str(pa.pid))
    try:
        nomes = ["Loja 1", "Loja 2", "Loja 3"]
        criados = {}
        for nome in nomes:
            _, perfil = chamar(porta_a, "POST", "/api/profiles", {"name": nome})
            raiz = Path(perfil["user_data_dir"])
            (raiz / "Default").mkdir(parents=True, exist_ok=True)
            (raiz / "Default" / "Cookies").write_bytes(nome.encode() * 4000)
            criados[nome] = perfil
        antes = {nome: arvore(Path(p["user_data_dir"])) for nome, p in criados.items()}
        conferir("desligado: nenhum perfil aguarda envio", not any(p["aguardando_envio"] for p in perfis(porta_a).values()))
        conferir("desligado: nada subindo", chamar(porta_a, "GET", "/api/subida")[1]["aguardando"] == 0)

        preparar_mac(porta_a, "Mac A")
        conferir("entrada ainda não concluída: nada aguarda nem sobe", chamar(porta_a, "GET", "/api/subida")[1]["aguardando"] == 0)

        (base / "fora-do-ar").write_text("")
        st, _ = chamar(porta_a, "POST", "/api/entrada/concluir")
        conferir("concluir a entrada com o servidor fora do ar", st == 200)
        esperar(lambda: not chamar(porta_a, "GET", "/api/subida")[1]["ativo"])
        fora = chamar(porta_a, "GET", "/api/subida")[1]
        conferir("servidor fora: os 3 perfis seguem aguardando, com o motivo", fora["aguardando"] == 3 and bool(fora["erro"]), str(fora))
        conferir("servidor fora: a lista mostra 'Aguardando envio' nos 3", all(p["aguardando_envio"] for p in perfis(porta_a).values()))
        conferir("servidor fora: nenhuma trava nem versão no servidor", not trava_no_servidor(base) and not versoes_no_servidor(base))

        (base / "fora-do-ar").unlink()
        vistos = []

        def andou():
            estado = chamar(porta_a, "GET", "/api/subida")[1]
            if estado["ativo"]:
                vistos.append((estado["posicao"], estado["total"]))
            return not estado["ativo"] and estado["aguardando"] == 0

        conferir("servidor voltou: o Manager sobe os perfis sozinho", esperar(andou, 90))
        final = chamar(porta_a, "GET", "/api/subida")[1]
        conferir("a faixa contou 3 de 3, um de cada vez", final["posicao"] == 3 and final["total"] == 3 and final["erro"] is None, f"{final} visto={vistos[:6]}")
        conferir("nenhum 'N de M' passou do total", all(n <= m == 3 for n, m in vistos if m))
        conferir("ninguém aguarda envio e nenhuma trava ficou", not any(p["aguardando_envio"] for p in perfis(porta_a).values()) and not trava_no_servidor(base))
        conferir("os arquivos dos 3 perfis continuam no A", all(arvore(Path(p["user_data_dir"])) == antes[n] for n, p in criados.items()))

        pb = subir(repo, base, "Mac B", porta_b)
        processos.append(pb)
        (base / "pids.txt").write_text(f"{pa.pid}\n{pb.pid}")
        preparar_mac(porta_b, "Mac B")
        chamar(porta_b, "POST", "/api/entrada/concluir")
        chamar(porta_b, "POST", "/api/catalogo/conferir")
        em_b = perfis(porta_b)
        conferir("o outro Mac vê os 3 perfis, como novos", sorted(em_b) == nomes and all(p["novo"] for p in em_b.values()))

        loja = criados["Loja 1"]["id"]
        st, _ = abrir(porta_a, loja)
        conferir("abrir um perfil depois da subida: abre e pega a trava", st == 200 and trava_no_servidor(base))
        st, ocupado = abrir(porta_b, loja)
        conferir("o outro Mac não abre enquanto o A está com ele", st == 409 and "Mac A" in json.dumps(ocupado), json.dumps(ocupado)[:80])
        conferir("A fecha e envia", fechar(porta_a, loja) == 200 and esperar(lambda: pendentes(porta_a) == []))
        st, _ = abrir(porta_b, loja)
        conferir("depois de fechado, o B abre e recebe os arquivos (o Cookies, byte a byte)", st == 200 and (Path(perfis(porta_b)["Loja 1"]["user_data_dir"]) / "Default" / "Cookies").read_bytes() == b"Loja 1" * 4000)
        fechar(porta_b, loja)
        conferir("nenhum perfil foi apagado", all(Path(p["user_data_dir"]).exists() for p in criados.values()))
    finally:
        for processo in processos:
            if processo.poll() is None:
                processo.terminate()
                processo.wait(timeout=60)
    conferir("os dois Managers pararam", all(p.poll() is not None for p in processos))
    sys.stdout.write("RESULTADO: " + ("FALHOU" if conferir.falhou else "tudo certo") + "\n")
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4])))
