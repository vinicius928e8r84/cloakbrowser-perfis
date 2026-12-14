import ast
from pathlib import Path

import coverage

from scripts.porteiro.corrida import sem_parametros


def inicio_da_instrucao(fonte):
    try:
        arvore = ast.parse(fonte)
    except (SyntaxError, ValueError):
        return {}
    dona = {}
    for no in ast.walk(arvore):
        if not isinstance(no, ast.stmt):
            continue
        tamanho = no.end_lineno - no.lineno
        for linha in range(no.lineno, no.end_lineno + 1):
            if linha not in dona or tamanho < dona[linha][0]:
                dona[linha] = (tamanho, no.lineno)
    return {linha: inicio for linha, (_, inicio) in dona.items()}


class Cobertura:
    def __init__(self, arquivo, pasta):
        self._pasta = Path(pasta).resolve()
        self._cov = coverage.Coverage(data_file=str(arquivo), config_file=False)
        self._cov.set_option("report:exclude_lines", [])
        self._cov.load()
        self._dados = self._cov.get_data()
        self._medidos = {Path(nome).resolve(): nome for nome in self._dados.measured_files()}
        self._testes = {}

    def _medido(self, caminho):
        return self._medidos.get((self._pasta / caminho).resolve())

    def arquivos(self):
        dentro = [nome for nome in self._medidos if nome.is_relative_to(self._pasta)]
        return sorted(nome.relative_to(self._pasta).as_posix() for nome in dentro)

    def instrucoes(self, caminho):
        _, instrucoes, _, faltam, _ = self._cov.analysis2(str(self._pasta / caminho))
        return set(instrucoes), set(faltam)

    def testes_por_linha(self, caminho):
        if caminho not in self._testes:
            medido = self._medido(caminho)
            bruto = self._dados.contexts_by_lineno(medido) if medido else {}
            self._testes[caminho] = {
                linha: {sem_parametros(contexto.rsplit("|", 1)[0]) for contexto in contextos if contexto}
                for linha, contextos in bruto.items()
            }
        return self._testes[caminho]

    def testes(self, caminho, inicio, fim):
        por_linha = self.testes_por_linha(caminho)
        fonte = (self._pasta / caminho).read_text(encoding="utf-8", errors="replace")
        linhas = set(range(inicio, fim + 1)) | {inicio_da_instrucao(fonte).get(inicio, inicio)}
        achados = set()
        for linha in linhas:
            achados |= por_linha.get(linha, set())
        return achados

    def testes_do_arquivo(self, caminho):
        achados = set()
        for testes in self.testes_por_linha(caminho).values():
            achados |= testes
        return achados
