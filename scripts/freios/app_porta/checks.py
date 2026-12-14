from datetime import datetime, timezone

LIMITE_DO_TEXTO = 60000
RETENTAR = "retentar"
POR_PAGINA = 100


class Resultado:
    def __init__(self, ok, titulo, texto, retentar=False):
        self.ok = ok
        self.titulo = titulo
        self.texto = texto
        self.retentar = retentar

    @property
    def conclusao(self):
        return "success" if self.ok else "failure"


def agora_em_texto():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cortar(texto):
    if len(texto) <= LIMITE_DO_TEXTO:
        return texto
    return "[o começo da saída foi cortado]\n" + texto[-LIMITE_DO_TEXTO:]


def saida_de(resultado):
    return {"title": resultado.titulo[:200], "summary": cortar(resultado.texto) or resultado.titulo}


def corridas_do_commit(cliente, sha):
    corridas = []
    pagina = 1
    while True:
        lote = cliente.pedir("GET", f"commits/{sha}/check-runs?per_page={POR_PAGINA}&page={pagina}")["check_runs"]
        corridas.extend(lote)
        if len(lote) < POR_PAGINA:
            return corridas
        pagina += 1


def corrida_nossa(cliente, corridas, nome):
    nossas = [
        run for run in corridas
        if run.get("name") == nome and str((run.get("app") or {}).get("id")) == str(cliente.config.app_id)
    ]
    return max(nossas, key=lambda run: run["id"]) if nossas else None


def esta_pronta(run, resultado=None):
    if run is None or run.get("status") != "completed" or run.get("external_id") == RETENTAR:
        return False
    if resultado is None:
        return True
    saida = run.get("output") or {}
    return run.get("conclusion") == resultado.conclusao and (saida.get("summary") or "") == saida_de(resultado)["summary"]


def comecar(cliente, sha, nome, run):
    corpo = {"status": "in_progress", "started_at": agora_em_texto(), "external_id": ""}
    if run is None:
        return cliente.pedir("POST", "check-runs", {"name": nome, "head_sha": sha, **corpo})["id"]
    cliente.pedir("PATCH", f"check-runs/{run['id']}", corpo)
    return run["id"]


def concluir(cliente, sha, nome, run_id, resultado):
    corpo = {
        "status": "completed",
        "conclusion": resultado.conclusao,
        "completed_at": agora_em_texto(),
        "external_id": RETENTAR if resultado.retentar else "",
        "output": saida_de(resultado),
    }
    if run_id is None:
        cliente.pedir("POST", "check-runs", {"name": nome, "head_sha": sha, **corpo})
    else:
        cliente.pedir("PATCH", f"check-runs/{run_id}", corpo)
