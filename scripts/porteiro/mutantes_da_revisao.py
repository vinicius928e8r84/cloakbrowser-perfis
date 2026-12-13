import argparse
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from scripts.freios import registro_da_pr, registro_estruturado, saida_utf8
from scripts.freios.github_api import Cliente, ErroDoGitHub
from scripts.freios.registrar_na_pr import repositorio_do_origin
from scripts.porteiro import corrida, inventario, oficina, tela

PASSOU, FALHOU, NAO_RODOU = "passou", "falhou", "não rodou"
CONFERIU, REPROVOU, NAO_CONFERIU = 0, 1, 2
LINHAS_DA_SAIDA = 15
DESCRICAO = (
    "Reconfere os mutantes do registro de revisão: cada teste citado tem de passar no código como está "
    "e falhar com a troca aplicada. \"baixar\" lê do GitHub o registro que o check Registro da PR aceita; "
    "\"conferir\" roda os testes no checkout da PR."
)


class NaoDeuParaConferir(RuntimeError):
    pass


@dataclass(frozen=True)
class Troca:
    arquivo: str
    linha: int
    de: str
    para: str
    teste: str

    @property
    def nome(self):
        return f"{self.arquivo}:{self.linha} ({self.de!r} por {self.para!r})"

    @property
    def arquivo_de_teste(self):
        return self.teste.split("::", 1)[0]

    @property
    def caso(self):
        return self.teste.split("::", 1)[1] if "::" in self.teste else ""

    @property
    def do_backend(self):
        return inventario.e_produto_do_backend(self.arquivo)


def trocas_de(registro):
    lidas = []
    for item in registro.get("mutantes") or []:
        try:
            lidas.append(Troca(str(item["arquivo"]), int(item["linha"]), str(item["de"]), str(item["para"]), str(item["teste"])))
        except (KeyError, TypeError, ValueError) as erro:
            raise NaoDeuParaConferir(f"mutante do registro sem arquivo, linha, de, para ou teste: {item!r}") from erro
    return lidas


def trocado(fonte, troca):
    linhas = fonte.splitlines(keepends=True)
    if not troca.de or troca.de == troca.para or not 1 <= troca.linha <= len(linhas) or troca.de not in linhas[troca.linha - 1]:
        return None
    linhas[troca.linha - 1] = linhas[troca.linha - 1].replace(troca.de, troca.para, 1)
    return "".join(linhas)


def _dentro(pasta, caminho):
    alvo = (Path(pasta) / caminho).resolve()
    return alvo.is_file() and alvo.is_relative_to(Path(pasta).resolve())


def falta_antes_de_rodar(pasta, troca):
    de_produto = troca.do_backend or inventario.e_produto_da_tela(troca.arquivo)
    if not de_produto or not _dentro(pasta, troca.arquivo):
        return f"{troca.arquivo} não é um arquivo de produto deste head"
    teste = troca.arquivo_de_teste
    if not inventario.e_arquivo_de_casos(teste) or teste.endswith(".py") != troca.do_backend or not _dentro(pasta, teste):
        return f"{troca.nome}: \"{teste}\" não é um arquivo de teste da mesma parte neste head"
    fonte = (Path(pasta) / troca.arquivo).read_text(encoding="utf-8", errors="replace")
    mudada = trocado(fonte, troca)
    if mudada is None:
        return f"{troca.nome}: a linha {troca.linha} não tem o trecho da troca"
    if troca.do_backend and not _compila(mudada):
        return f"{troca.nome}: com a troca o arquivo deixa de ser Python válido, e teste nenhum chega a rodar"
    return None


def _compila(fonte):
    try:
        compile(fonte, "<mutante>", "exec")
    except (SyntaxError, ValueError):
        return False
    return True


def rodar_no_backend(pasta, troca, limite):
    feita = corrida.pytest(pasta, [troca.teste], limite=limite, extras=("-x",))
    if feita.codigo == corrida.PASSOU and feita.com_estado("passou"):
        return PASSOU, feita.saida
    if feita.codigo == corrida.FALHOU_TESTE and feita.com_estado("falhou"):
        return FALHOU, feita.saida
    return NAO_RODOU, feita.saida


def rodar_na_tela(pasta, troca, limite):
    frontend = Path(pasta) / tela.FRONTEND
    with tempfile.TemporaryDirectory() as temporaria:
        relato = Path(temporaria) / "relato.json"
        arquivo = Path(troca.arquivo_de_teste).relative_to(tela.FRONTEND).as_posix()
        filtro = ["-t", re.escape(troca.caso)] if troca.caso else []
        comando = ["node", frontend.joinpath(*tela.VITEST), "run", "--reporter=json", f"--outputFile={relato}", arquivo, *filtro]
        _, saida = oficina.rodar(comando, frontend, limite=limite)
        try:
            lido = json.loads(relato.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return NAO_RODOU, saida
    casos = [caso.get("status") for arquivo in lido.get("testResults", []) for caso in arquivo.get("assertionResults", [])]
    if "failed" in casos:
        return FALHOU, saida
    return (PASSOU if lido.get("success") and "passed" in casos else NAO_RODOU), saida


def rodar(pasta, troca, limite):
    return (rodar_no_backend if troca.do_backend else rodar_na_tela)(pasta, troca, limite)


def _fim(saida):
    return "\n".join(f"      {linha}" for linha in saida.strip().splitlines()[-LINHAS_DA_SAIDA:])


def montar_a_copia(pasta, trabalho, trocas):
    copia = oficina.copiar(pasta, Path(trabalho) / "copia")
    if any(not troca.do_backend for troca in trocas):
        modulos = Path(pasta) / tela.FRONTEND / "node_modules"
        if not modulos.joinpath("vitest").exists():
            raise NaoDeuParaConferir("as dependências da tela não estão instaladas na PR (rode npm ci em frontend/)")
        tela.ligar_os_modulos(Path(pasta) / tela.FRONTEND, copia / tela.FRONTEND)
    return copia


def falta_da_troca(copia, troca, limite, sem_troca, rodar_o_teste=rodar):
    if troca.teste not in sem_troca:
        sem_troca[troca.teste] = rodar_o_teste(copia, troca, limite)
    estado, saida = sem_troca[troca.teste]
    if estado != PASSOU:
        return f"{troca.nome}: o teste {troca.teste} não passa no código como está ({estado}):\n{_fim(saida)}"
    alvo = Path(copia) / troca.arquivo
    original = alvo.read_bytes()
    alvo.write_text(trocado(original.decode("utf-8", errors="replace"), troca), encoding="utf-8")
    try:
        estado, saida = rodar_o_teste(copia, troca, limite)
    finally:
        alvo.write_bytes(original)
    if estado == PASSOU:
        return f"{troca.nome}: o teste {troca.teste} continua passando com a troca"
    if estado == NAO_RODOU:
        return f"{troca.nome}: com a troca o teste {troca.teste} não chegou a rodar até o fim:\n{_fim(saida)}"
    return None


def conferir(pasta, registro, limite, trabalho, rodar_o_teste=rodar):
    trocas = trocas_de(registro)
    faltas = [falta for falta in (falta_antes_de_rodar(pasta, troca) for troca in trocas) if falta]
    if faltas or not trocas:
        return trocas, faltas
    copia = montar_a_copia(pasta, trabalho, trocas)
    sem_troca = {}
    faltas = [falta_da_troca(copia, troca, limite, sem_troca, rodar_o_teste) for troca in trocas]
    return trocas, [falta for falta in faltas if falta]


def _dizer_ao_github(**valores):
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as arquivo:
            arquivo.writelines(f"{nome}={valor}\n" for nome, valor in valores.items())


def _sim(condicao):
    return "sim" if condicao else "nao"


def baixar(cliente, numero, destino):
    pr = registro_da_pr.ler(cliente, numero)
    if registro_da_pr.e_da_casa(pr.autor):
        _dizer_ao_github(tem="nao")
        print(f"A PR {numero} é da casa: a revisão dela não usa o registro estruturado, e não há mutante a reconferir.")
        return CONFERIU
    registro = registro_da_pr.registro_que_vale(pr)
    if registro is None:
        _dizer_ao_github(tem="nao")
        print(f"✗ A PR {numero} não tem, no head {pr.head}, um registro de revisão CLEAN que o check Registro da PR aceite.")
        return REPROVOU
    Path(destino).write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    trocas = trocas_de(registro)
    _dizer_ao_github(
        tem="sim", backend=_sim(any(troca.do_backend for troca in trocas)), tela=_sim(any(not troca.do_backend for troca in trocas)),
    )
    print(f"Registro da revisão da PR {numero} no head {pr.head}: {len(trocas)} mutante(s) a reconferir, em {destino}.")
    return CONFERIU


def conferir_o_arquivo(pasta, arquivo):
    registro = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    if not isinstance(registro, dict):
        raise NaoDeuParaConferir(f"{arquivo} não é um registro de revisão")
    limite = registro_estruturado.limites()["segundos_por_teste_citado"]
    with tempfile.TemporaryDirectory(prefix="porteiro-") as trabalho:
        trocas, faltas = conferir(pasta, registro, limite, trabalho)
    if faltas:
        print(f"✗ Mutantes da revisão: {len(faltas)} de {len(trocas)} não valem.\n")
        print("\n".join(f"  - {falta}" for falta in faltas))
        return REPROVOU
    print(f"Mutantes da revisão: {len(trocas)} reconferido(s); cada teste citado passa como está e falha com a troca.")
    return CONFERIU


def main(argv, env):
    analisador = argparse.ArgumentParser(prog="python -m scripts.porteiro.mutantes_da_revisao", description=DESCRICAO)
    analisador.add_argument("comando", choices=["baixar", "conferir"])
    analisador.add_argument("--registro", required=True, help="arquivo JSON do registro (baixar escreve; conferir lê)")
    analisador.add_argument("--numero", help="número da PR (baixar)")
    analisador.add_argument("--repo", help="<dono/repo>; padrão: GITHUB_REPOSITORY ou o origin (baixar)")
    analisador.add_argument("--pr", default=".", help="pasta com o checkout do head da PR (conferir)")
    args = analisador.parse_args(argv)
    try:
        if args.comando == "conferir":
            return conferir_o_arquivo(args.pr, args.registro)
        repo = args.repo or env.get("GITHUB_REPOSITORY") or repositorio_do_origin()
        if not repo or not re.fullmatch(r"\d+", args.numero or ""):
            print("uso: python -m scripts.porteiro.mutantes_da_revisao baixar --numero <PR> --registro <arquivo> [--repo <dono/repo>]")
            return NAO_CONFERIU
        return baixar(Cliente({**env, "GITHUB_REPOSITORY": repo}), args.numero, args.registro)
    except (ErroDoGitHub, NaoDeuParaConferir, OSError, ValueError) as erro:
        print(f"✗ Não deu para reconferir os mutantes: {erro}")
        return NAO_CONFERIU


if __name__ == "__main__":
    saida_utf8.configurar()
    sys.exit(main(sys.argv[1:], dict(os.environ)))
