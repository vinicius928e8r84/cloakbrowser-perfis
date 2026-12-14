import json
import os
import posixpath
from dataclasses import dataclass, field
from pathlib import Path

from scripts.porteiro import antigos, diferenca, inventario, oficina, stryker
from scripts.porteiro.antigos import Pedido

FRONTEND = "frontend"
SEGUNDOS_DOS_TESTES_DA_MAIN = 1800
VITEST = ("node_modules", "vitest", "vitest.mjs")


class NaoDeuParaMedir(RuntimeError):
    pass


@dataclass(frozen=True)
class Plano:
    head: str
    produto: dict = field(default_factory=dict)
    casos_antigos: tuple = ()
    casos_alterados: dict = field(default_factory=dict)
    versoes_da_main: dict = field(default_factory=dict)

    @property
    def tem_trabalho(self):
        return bool(self.produto or self.casos_antigos)


def _na_tela(caminho):
    return posixpath.relpath(caminho, FRONTEND)


def _casos_alterados(raiz, head, mudanca, antes):
    if mudanca.estado != "M":
        return {}
    depois = diferenca.texto(raiz, head, mudanca.caminho) or ""
    linhas = inventario.casos_alterados_da_tela(antes.decode("utf-8", errors="replace"), depois)
    return {_na_tela(mudanca.caminho): linhas} if linhas is None or linhas else {}


def planejar(raiz, base, head):
    produto, casos_antigos, alterados, versoes = {}, [], {}, {}
    for mudanca in diferenca.mudancas(raiz, base, head):
        caminho = mudanca.caminho
        if not caminho.startswith(FRONTEND + "/"):
            continue
        if inventario.e_produto_da_tela(caminho) and mudanca.estado != "D":
            produto[_na_tela(caminho)] = diferenca.linhas_novas(raiz, base, head, caminho)
        if inventario.e_arquivo_de_casos(caminho) and mudanca.estado != "A":
            versoes[caminho] = diferenca.ler(raiz, base, caminho)
            casos_antigos.append(_na_tela(caminho))
            alterados.update(_casos_alterados(raiz, head, mudanca, versoes[caminho]))
    return Plano(head, produto, tuple(sorted(casos_antigos)), alterados, versoes)


def _placar(achados, estados):
    mortos = [m for m, estado in estados.items() if estado in stryker.MORTOS]
    vivos = [m for m, estado in estados.items() if estado in stryker.VIVOS]
    por_estado = {}
    for estado in estados.values():
        por_estado[estado] = por_estado.get(estado, 0) + 1
    return {
        "achados": achados, "julgados": len(estados), "mortos": len(mortos), "vivos": len(vivos),
        "fora_da_conta": len(estados) - len(mortos) - len(vivos), "por_estado": dict(sorted(por_estado.items())),
        "sobreviventes": [{"mutante": m.nome, "estado": estados[m]} for m in sorted(vivos)], "erros": [],
    }


def _cobertura(estados):
    com_mutante, cobertas = set(), set()
    for mutante, estado in estados.items():
        if estado not in stryker.MORTOS + stryker.VIVOS:
            continue
        com_mutante.add((mutante.arquivo, mutante.linha))
        if estado != "NoCoverage":
            cobertas.add((mutante.arquivo, mutante.linha))
    faltam = {}
    for arquivo, linha in sorted(com_mutante - cobertas):
        faltam.setdefault(f"{FRONTEND}/{arquivo}", []).append(linha)
    return {"linhas": len(com_mutante), "cobertas": len(cobertas), "faltam": faltam}


def _das_linhas_novas(frontend, plano, limites, trabalho, opcoes):
    faixas = {arquivo: stryker.faixas_das_linhas(linhas) for arquivo, linhas in sorted(plano.produto.items()) if linhas}
    candidatos = stryker.listar(frontend, faixas, trabalho)
    sorteados = stryker.sortear(candidatos, limites["teto_de_mutantes"], plano.head)
    estados = stryker.rodar(frontend, stryker.faixas_dos_mutantes(sorteados), trabalho, "linhas-novas", **opcoes)
    return _placar(len(candidatos), estados), _cobertura(estados)


def ligar_os_modulos(frontend, copia):
    modulos = Path(copia) / "node_modules"
    modulos.mkdir()
    for item in (Path(frontend) / "node_modules").resolve().iterdir():
        os.symlink(item, modulos / item.name, target_is_directory=item.is_dir())


def _montar_a_antiga(pasta, plano, trabalho):
    antiga = Path(trabalho) / "antiga"
    oficina.copiar(Path(pasta) / FRONTEND, antiga / FRONTEND)
    ligar_os_modulos(Path(pasta) / FRONTEND, antiga / FRONTEND)
    oficina.sobrepor(antiga, plano.versoes_da_main)
    return antiga / FRONTEND


def _falhas(relato, frontend):
    falhas = []
    for arquivo in relato.get("testResults", []):
        nome = Path(arquivo["name"]).resolve().relative_to(Path(frontend).resolve()).as_posix()
        casos = [caso["fullName"].strip() for caso in arquivo.get("assertionResults", []) if caso.get("status") == "failed"]
        if arquivo.get("status") == "failed" and not casos:
            casos = ["o arquivo inteiro"]
        falhas += [(nome, caso) for caso in casos]
    return sorted(falhas)


def _rodar_os_testes(frontend, arquivos, saida):
    Path(saida).unlink(missing_ok=True)
    comando = ["node", Path(frontend).joinpath(*VITEST), "run", "--reporter=json", f"--outputFile={saida}", *arquivos]
    codigo, texto = oficina.rodar(comando, frontend, limite=SEGUNDOS_DOS_TESTES_DA_MAIN)
    try:
        return _falhas(json.loads(Path(saida).read_text(encoding="utf-8")), frontend)
    except (OSError, ValueError) as erro:
        raise NaoDeuParaMedir(f"o vitest não deixou relatório (código {codigo}):\n{texto[-3000:]}") from erro


def _pedidos_das_falhas(so_na_main):
    por_arquivo = {}
    for arquivo, caso in so_na_main:
        por_arquivo.setdefault(f"{FRONTEND}/{arquivo}", []).append(caso)
    return [Pedido(antigos.FALHA, arquivo, ", ".join(casos)) for arquivo, casos in sorted(por_arquivo.items())]


def _produto(frontend):
    achados = []
    for arquivo in sorted((Path(frontend) / "src").rglob("*")):
        dentro = arquivo.relative_to(frontend).as_posix()
        if arquivo.is_file() and inventario.e_produto_da_tela(f"{FRONTEND}/{dentro}"):
            achados.append(dentro)
    return achados


def _faixas_que_a_pr_nao_mexeu(frontend, plano, arquivos):
    faixas = {}
    for arquivo in arquivos:
        novas = plano.produto.get(arquivo)
        if not novas:
            faixas[arquivo] = True
            continue
        total = len((Path(frontend) / arquivo).read_text(encoding="utf-8", errors="replace").splitlines())
        antigas = stryker.faixas_das_linhas(set(range(1, total + 1)) - novas)
        if antigas:
            faixas[arquivo] = antigas
    return faixas


def _testes_alterados(plano, testes):
    escolhidos = set()
    for arquivo, linhas in plano.casos_alterados.items():
        do_arquivo = [teste for teste in testes if teste["arquivo"] == arquivo]
        nas_linhas = [teste for teste in do_arquivo if linhas is not None and teste["linha"] in linhas]
        escolhidos.update(teste["id"] for teste in (nas_linhas or do_arquivo))
    return escolhidos


def _enfraquecidos(frontend, antiga, plano, limites, trabalho, opcoes):
    arquivos = sorted(plano.casos_alterados)
    faixas = _faixas_que_a_pr_nao_mexeu(frontend, plano, _produto(antiga))
    testes, cobertos = stryker.mapear(antiga, faixas, trabalho, "mapa", testes=arquivos, **opcoes)
    alterados = _testes_alterados(plano, testes)
    candidatos = sorted(mutante for mutante, de_quem in cobertos.items() if not alterados.isdisjoint(de_quem))
    sorteados = stryker.sortear(candidatos, limites["teto_de_mutantes_do_teste_alterado"], plano.head)
    antes = stryker.rodar(antiga, stryker.faixas_dos_mutantes(sorteados), trabalho, "antes", testes=arquivos, **opcoes)
    matava = [mutante for mutante in candidatos if antes.get(mutante) == "Killed"]
    depois = stryker.rodar(frontend, stryker.faixas_dos_mutantes(matava), trabalho, "depois", testes=arquivos, **opcoes)
    vivos = [mutante for mutante in matava if depois.get(mutante) in stryker.VIVOS]
    pedidos = [Pedido(antigos.FRACO, ", ".join(f"{FRONTEND}/{a}" for a in arquivos), mutante.nome) for mutante in vivos]
    resumo = {
        "casos_alterados": len(alterados), "candidatos": len(candidatos), "sorteados": len(set(candidatos) & set(antes)),
        "a_main_matava": len(matava), "a_pr_deixa_viver": len(vivos),
    }
    return pedidos, resumo


def _preparar(pasta):
    frontend = Path(pasta) / FRONTEND
    if not (frontend / "node_modules" / "vitest").is_dir():
        raise NaoDeuParaMedir("as dependências da tela não estão instaladas na PR (rode npm ci em frontend/)")
    if not stryker.instalado():
        raise NaoDeuParaMedir(f"o StrykerJS do porteiro não está instalado (rode {stryker.INSTALAR})")
    stryker.ligar_o_vitest(frontend)
    return frontend


def conferir(pasta, plano, limites, trabalho, quantas):
    if not plano.tem_trabalho:
        return {"pedidos": [], "nada_a_conferir": True}
    frontend = _preparar(pasta)
    trabalho = Path(trabalho)
    opcoes = {"quantas": quantas, "limite": limites["segundos_da_tela"]}
    resultado, pedidos = {}, []
    try:
        if plano.produto:
            resultado["mutacao"], resultado["cobertura"] = _das_linhas_novas(frontend, plano, limites, trabalho, opcoes)
        if plano.casos_antigos:
            antiga = _montar_a_antiga(pasta, plano, trabalho)
            na_main = _rodar_os_testes(antiga, plano.casos_antigos, trabalho / "antiga.json")
            ainda_existem = [arquivo for arquivo in plano.casos_antigos if (frontend / arquivo).is_file()]
            na_pr = set(_rodar_os_testes(frontend, ainda_existem, trabalho / "nova.json")) if na_main and ainda_existem else set()
            so_na_main = [falha for falha in na_main if falha not in na_pr]
            pedidos += _pedidos_das_falhas(so_na_main)
            resultado["testes_da_main"] = {
                "falharam": [f"{FRONTEND}/{a} > {c}" for a, c in so_na_main],
                "falham_tambem_na_pr": [f"{FRONTEND}/{a} > {c}" for a, c in na_main if (a, c) in na_pr],
            }
            if plano.casos_alterados:
                fracos, resultado["enfraquecimento"] = _enfraquecidos(frontend, antiga, plano, limites, trabalho, opcoes)
                pedidos += fracos
    except stryker.ErroDoStryker as erro:
        raise NaoDeuParaMedir(str(erro)) from erro
    return {**resultado, "pedidos": sorted(pedidos)}
