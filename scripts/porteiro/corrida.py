import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from scripts.porteiro import oficina

PLUGINS = Path(__file__).resolve().parent / "plugins"
SEM_ARQUIVO_DE_COBERTURA = Path(__file__).resolve().parent / "cobertura.ini"
PASSOU, FALHOU_TESTE, INTERROMPIDO, SEM_TESTES = 0, 1, 2, 5


@dataclass(frozen=True)
class Corrida:
    codigo: int
    saida: str
    estados: dict = field(default_factory=dict)
    duracoes: dict = field(default_factory=dict)

    def com_estado(self, estado):
        return sorted(caso for caso, achado in self.estados.items() if achado == estado)

    @property
    def relatou(self):
        return bool(self.estados) or self.codigo == SEM_TESTES


def sem_parametros(caso):
    return caso.split("[", 1)[0]


def _ler_relato(arquivo):
    try:
        return json.loads(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def pytest(pasta, alvos, *, cobertura=None, limite=None, extras=(), python=None):
    comando = [python or sys.executable, "-P", "-m", "pytest", *alvos, "-q", "-p", "no:cacheprovider", "-p", "porteiro_relator", *extras]
    with tempfile.TemporaryDirectory() as temporaria:
        relato = Path(temporaria) / "relato.json"
        ambiente = {"PYTHONPATH": str(PLUGINS), "PORTEIRO_RELATO": str(relato)}
        if cobertura is not None:
            comando += ["--cov=backend", "--cov-context=test", "--cov-report=", f"--cov-config={SEM_ARQUIVO_DE_COBERTURA}"]
            ambiente["COVERAGE_FILE"] = str(cobertura)
        codigo, saida = oficina.rodar(comando, pasta, ambiente, limite)
        lido = _ler_relato(relato)
    return Corrida(codigo, saida, lido.get("estados", {}), lido.get("duracoes", {}))
