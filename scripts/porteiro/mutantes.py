from dataclasses import dataclass

import cosmic_ray.plugins
from cosmic_ray.ast import ast_nodes, get_ast
from cosmic_ray.mutating import mutate_code


@dataclass(frozen=True, order=True)
class Mutante:
    arquivo: str
    inicio: int
    fim: int
    operador: str
    ocorrencia: int

    @property
    def nome(self):
        return f"{self.arquivo}:{self.inicio} {self.operador.split('/', 1)[-1]} #{self.ocorrencia}"


def operadores():
    for nome in sorted(cosmic_ray.plugins.operator_names()):
        classe = cosmic_ray.plugins.get_operator(nome)
        if not classe.arguments():
            yield nome, classe()


def listar(arquivo, fonte):
    arvore = get_ast(fonte)
    nos = list(ast_nodes(arvore))
    achados = []
    for nome, operador in operadores():
        posicoes = [posicao for no in nos for posicao in operador.mutation_positions(no)]
        achados += [Mutante(arquivo, inicio[0], fim[0], nome, ocorrencia) for ocorrencia, (inicio, fim) in enumerate(posicoes)]
    return sorted(achados)


def aplicar(fonte, mutante):
    operador = cosmic_ray.plugins.get_operator(mutante.operador)()
    return mutate_code(fonte, operador, mutante.ocorrencia)


def nas_linhas(mutantes, linhas):
    return [m for m in mutantes if not linhas.isdisjoint(range(m.inicio, m.fim + 1))]
