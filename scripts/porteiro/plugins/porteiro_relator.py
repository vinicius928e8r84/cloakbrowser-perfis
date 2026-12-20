import json
import os

ESTADOS = {}
DURACOES = {}
PESO = {"passou": 0, "pulou": 1, "falhou": 2}


def _estado(relato):
    if relato.failed:
        return "falhou"
    if relato.skipped or hasattr(relato, "wasxfail"):
        return "pulou"
    return "passou"


def pytest_runtest_logreport(report):
    estado = _estado(report)
    anterior = ESTADOS.get(report.nodeid, "passou")
    ESTADOS[report.nodeid] = estado if PESO[estado] > PESO[anterior] else anterior
    DURACOES[report.nodeid] = DURACOES.get(report.nodeid, 0.0) + float(getattr(report, "duration", 0.0))


def pytest_collectreport(report):
    if report.failed:
        ESTADOS[report.nodeid or "coleta"] = "falhou"


def pytest_sessionfinish(session, exitstatus):
    destino = os.environ.get("PORTEIRO_RELATO")
    if not destino:
        return
    with open(destino, "w", encoding="utf-8") as arquivo:
        json.dump({"codigo": int(exitstatus), "estados": ESTADOS, "duracoes": DURACOES}, arquivo)
