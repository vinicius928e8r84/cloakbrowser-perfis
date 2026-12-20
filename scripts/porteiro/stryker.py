import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from scripts.porteiro import oficina, sorteio

PASTA = Path(__file__).resolve().parent / "stryker"
MODULOS = PASTA / "node_modules"
NUCLEO = MODULOS / "@stryker-mutator" / "core" / "bin" / "stryker.js"
PLUGIN = MODULOS / "@stryker-mutator" / "vitest-runner" / "dist" / "src" / "index.js"
LISTAR = PASTA / "listar.mjs"
PLANO = PASTA / "plano.mjs"
RELATOR_DO_PLANO = "porteiro-plano"
INSTALAR = "npm ci --ignore-scripts --no-audit --no-fund --legacy-peer-deps --prefix scripts/porteiro/stryker"
ATE_O_FIM_DA_LINHA = 1_000_000
MORTOS = ("Killed", "Timeout")
VIVOS = ("Survived", "NoCoverage")
CONFIGURACOES_DO_VITEST = ("vitest.config.ts", "vitest.config.mts", "vitest.config.js", "vitest.config.mjs")
LINHAS_DA_SAIDA = 40


class ErroDoStryker(RuntimeError):
    pass


@dataclass(frozen=True, order=True)
class Mutante:
    arquivo: str
    linha: int
    coluna: int
    linha_final: int
    coluna_final: int
    mutador: str
    troca: str

    @property
    def nome(self):
        onde = f"{self.linha}:{self.coluna}-{self.linha_final}:{self.coluna_final}"
        return f"frontend/{self.arquivo}:{onde} {self.mutador} {self.troca[:40]!r}"

    @property
    def faixa(self):
        return (self.linha, self.coluna - 1, self.linha_final, self.coluna_final - 1)

    def contem(self, outro):
        mesmo = self.arquivo == outro.arquivo
        comeca = (self.linha, self.coluna) <= (outro.linha, outro.coluna)
        return mesmo and comeca and (self.linha_final, self.coluna_final) >= (outro.linha_final, outro.coluna_final)


def instalado():
    return NUCLEO.is_file() and PLUGIN.is_file() and shutil.which("node") is not None


def ligar_o_vitest(frontend):
    alvo = (Path(frontend) / "node_modules" / "vitest").resolve()
    atalho = MODULOS / "vitest"
    if atalho.is_symlink() and atalho.resolve() == alvo:
        return
    if atalho.is_symlink():
        atalho.unlink()
    if not atalho.exists():
        atalho.symlink_to(alvo, target_is_directory=True)


def faixas_das_linhas(linhas):
    faixas, inicio, anterior = [], None, None
    for linha in sorted(linhas):
        if anterior is not None and linha != anterior + 1:
            faixas.append((inicio, 0, anterior, ATE_O_FIM_DA_LINHA))
            inicio = None
        inicio = linha if inicio is None else inicio
        anterior = linha
    return faixas + ([(inicio, 0, anterior, ATE_O_FIM_DA_LINHA)] if inicio is not None else [])


def faixas_dos_mutantes(mutantes):
    faixas = {}
    for mutante in sorted(mutantes):
        faixas.setdefault(mutante.arquivo, []).append(mutante.faixa)
    return faixas


def _fim(saida):
    return "\n".join(saida.strip().splitlines()[-LINHAS_DA_SAIDA:])


def listar(frontend, faixas, trabalho):
    if not faixas:
        return []
    trabalho = Path(trabalho)
    trabalho.mkdir(parents=True, exist_ok=True)
    pedido, resposta = trabalho / "pedido.json", trabalho / "mutantes.json"
    pedido.write_text(json.dumps({arquivo: onde if onde is True else [list(f) for f in onde] for arquivo, onde in faixas.items()}), encoding="utf-8")
    resposta.unlink(missing_ok=True)
    codigo, saida = oficina.rodar(["node", LISTAR, Path(frontend).resolve(), pedido, resposta], PASTA)
    if codigo != 0 or not resposta.exists():
        raise ErroDoStryker(f"não deu para listar os mutantes da tela (código {codigo}):\n{_fim(saida)}")
    return sorted(Mutante(**item) for item in json.loads(resposta.read_text(encoding="utf-8")))


def sortear(mutantes, teto, semente):
    if len(mutantes) <= teto:
        return list(mutantes)
    escolhidos, pontas = set(), []
    for mutante in sorteio.embaralhar(mutantes, semente):
        dentro = {outro for outro in mutantes if mutante.contem(outro)}
        if dentro <= escolhidos or len(escolhidos | dentro) > teto:
            continue
        escolhidos |= dentro
        pontas.append(mutante)
        if len(escolhidos) == teto:
            break
    return sorted(pontas)


def _padroes(faixas):
    padroes = []
    for arquivo, onde in sorted(faixas.items()):
        if onde is True:
            padroes.append(arquivo)
            continue
        padroes += [f"{arquivo}:{linha}:{coluna}-{linha_final}:{coluna_final}" for linha, coluna, linha_final, coluna_final in onde]
    return padroes


def _configuracao(frontend, faixas, temporaria, quantas, testes):
    configuracao = {
        "testRunner": "vitest", "plugins": [str(PLUGIN)], "coverageAnalysis": "perTest", "reporters": [],
        "mutate": _padroes(faixas), "tempDirName": str(temporaria), "tsconfigFile": "sem-tsconfig.json",
        "disableTypeChecks": True, "concurrency": quantas, "allowEmpty": True, "cleanTempDir": "always",
    }
    do_vitest = [nome for nome in CONFIGURACOES_DO_VITEST if (Path(frontend) / nome).is_file()]
    if do_vitest:
        configuracao["vitest"] = {"configFile": do_vitest[0]}
    if testes:
        configuracao["testFiles"] = sorted(testes)
    return configuracao


def _do_relatorio(relatorio):
    estados = {}
    for arquivo, dados in json.loads(Path(relatorio).read_text(encoding="utf-8"))["files"].items():
        for m in dados["mutants"]:
            inicio, fim = m["location"]["start"], m["location"]["end"]
            mutante = Mutante(arquivo, inicio["line"], inicio["column"], fim["line"], fim["column"], m["mutatorName"], m.get("replacement") or "")
            estados[mutante] = m["status"]
    return estados


def _do_plano(arquivo, frontend):
    lido = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    raiz = Path(frontend).resolve()

    def de_dentro(caminho):
        return Path(caminho).resolve().relative_to(raiz).as_posix() if caminho else None

    testes = [{**teste, "arquivo": de_dentro(teste["arquivo"])} for teste in lido["testes"]]
    cobertos = {}
    for m in lido["mutantes"]:
        if m["estatico"]:
            continue
        mutante = Mutante(de_dentro(m["arquivo"]), m["linha"], m["coluna"], m["linha_final"], m["coluna_final"], m["mutador"], m["troca"])
        cobertos[mutante] = frozenset(m["testes"])
    return testes, cobertos


def _executar(frontend, faixas, trabalho, nome, quantas, limite, testes, ajuste, resposta, extras=None):
    trabalho = Path(trabalho)
    trabalho.mkdir(parents=True, exist_ok=True)
    arquivo = trabalho / f"{nome}.conf.json"
    configuracao = {**_configuracao(frontend, faixas, trabalho / f"{nome}-tmp", quantas, testes), **ajuste}
    arquivo.write_text(json.dumps(configuracao, indent=1), encoding="utf-8")
    Path(resposta).unlink(missing_ok=True)
    codigo, saida = oficina.rodar(["node", NUCLEO, "run", arquivo], frontend, extras, limite)
    if codigo != 0:
        raise ErroDoStryker(f"o StrykerJS não chegou ao fim em {nome} (código {codigo}):\n{_fim(saida)}")
    return saida


def rodar(frontend, faixas, trabalho, nome, *, quantas, limite, testes=None):
    if not faixas:
        return {}
    relatorio = Path(trabalho) / f"{nome}.json"
    ajuste = {"reporters": ["json"], "jsonReporter": {"fileName": str(relatorio)}}
    saida = _executar(frontend, faixas, trabalho, nome, quantas, limite, testes, ajuste, relatorio)
    if not relatorio.exists():
        raise ErroDoStryker(f"o StrykerJS não deixou relatório em {nome}:\n{_fim(saida)}")
    return _do_relatorio(relatorio)


def mapear(frontend, faixas, trabalho, nome, *, quantas, limite, testes):
    if not faixas:
        return [], {}
    plano = Path(trabalho) / f"{nome}.json"
    ajuste = {"plugins": [str(PLUGIN), str(PLANO)], "reporters": [RELATOR_DO_PLANO]}
    _executar(frontend, faixas, trabalho, nome, quantas, limite, testes, ajuste, plano, {"PORTEIRO_PLANO": str(plano)})
    return _do_plano(plano, frontend) if plano.exists() else ([], {})
