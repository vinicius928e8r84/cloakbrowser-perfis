import sys
from pathlib import Path

from aquecimento_api import chamar, conferir, subir


def prova(repo, base, porta):
    base.mkdir(parents=True, exist_ok=True)
    processo = subir(repo, base, porta)
    (base / "pids.txt").write_text(str(processo.pid))
    try:
        _, perfil = chamar(porta, "POST", "/api/profiles", {"name": "Perfil de prova", "locale": "pt-BR"})
        raiz = f"/api/profiles/{perfil['id']}"

        st, resposta = chamar(porta, "POST", f"{raiz}/aquecimento/assumir")
        conferir("assumir sem aquecimento andando não faz nada", st == 200 and resposta == {"assumido": False}, str(resposta))

        st, _ = chamar(porta, "POST", "/api/profiles/inexistente/aquecimento/assumir")
        conferir("assumir em perfil que não existe: 404", st == 404)

        st, estado = chamar(porta, "GET", f"{raiz}/aquecimento")
        conferir("o estado continua sem aquecimento andando", st == 200 and estado["andamento"] is None and estado["ultimo"] is None)

        st, depois = chamar(porta, "GET", raiz)
        conferir("o perfil continua igual", st == 200 and depois["id"] == perfil["id"] and not depois["humanize"])

        sys.stdout.write("RESULTADO: tudo certo\n" if not conferir.falhou else "RESULTADO: FALHOU\n")
    finally:
        processo.terminate()
    return 1 if conferir.falhou else 0


if __name__ == "__main__":
    sys.exit(prova(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])))
