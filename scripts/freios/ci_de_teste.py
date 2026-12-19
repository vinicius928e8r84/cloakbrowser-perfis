from scripts.freios import ci_exigido
from scripts.freios.ci_exigido import APP_DO_ACTIONS, QUALIDADE, TESTES_NA_BASE, TRAVA

HEAD = "a" * 40
SISTEMAS = ("ubuntu-latest", "windows-latest", "macos-latest")
TODOS = [QUALIDADE, TESTES_NA_BASE, TRAVA, *(f"Verificação ({so})" for so in SISTEMAS)]


def corrida(nome, numero=1, head=HEAD, app=APP_DO_ACTIONS, status="completed", conclusao="success"):
    return {
        "id": numero, "name": nome, "head_sha": head, "app": {"id": app}, "status": status, "conclusion": conclusao,
        "check_suite": {"id": 1000 + numero},
    }


def corridas_boas(head=HEAD):
    return [corrida(nome, numero, head) for numero, nome in enumerate(TODOS, 1)]


def origens_de(corridas, evento="pull_request", head=None):
    return {
        corrida["check_suite"]["id"]: [
            {"path": ci_exigido.arquivo_do_workflow(corrida["name"]), "event": evento, "head_sha": head or corrida["head_sha"]}
        ]
        for corrida in corridas
    }


def ci_verde(head=HEAD):
    corridas = corridas_boas(head)
    return {"corridas": corridas, "origens": origens_de(corridas)}


def troca(corridas, nome, **mudancas):
    return [{**c, **mudancas} if c["name"] == nome else c for c in corridas]


def texto_de_mentira(caminho, ref=None):
    if "test" in caminho:
        return "def test_limite():\n    pass\n"
    return "if a <= b and a > b or not c: a + b\n" * 40


def rodadas_de_mentira(suite):
    return origens_de(corridas_boas()).get(suite, [])
