from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from scripts.porteiro import antigos, corrida, diferenca, inventario, julgamento, mutantes, oficina, sorteio
from scripts.porteiro.antigos import Pedido
from scripts.porteiro.cobertura import Cobertura

TODOS_OS_TESTES = "backend/tests"
LINHAS_DA_SAIDA = 40


class NaoDeuParaMedir(RuntimeError):
    pass


@dataclass(frozen=True)
class Plano:
    head: str
    produto: dict = field(default_factory=dict)
    casos_antigos: tuple = ()
    casos_alterados: dict = field(default_factory=dict)
    versoes_da_main: dict = field(default_factory=dict)

    def e_alterado(self, caso):
        arquivo, _, nome = caso.partition("::")
        if arquivo not in self.casos_alterados:
            return False
        nomes = self.casos_alterados[arquivo]
        return nomes is None or nome in nomes

    @property
    def tem_trabalho(self):
        return bool(self.produto or self.casos_antigos)


def _casos_alterados(raiz, head, mudanca, antes):
    if mudanca.estado != "M":
        return {}
    depois = diferenca.texto(raiz, head, mudanca.caminho) or ""
    nomes = inventario.casos_alterados_de_python(antes.decode("utf-8", errors="replace"), depois)
    return {mudanca.caminho: nomes} if nomes is None or nomes else {}


def planejar(raiz, base, head):
    produto, antigos_, alterados, versoes = {}, [], {}, {}
    for mudanca in diferenca.mudancas(raiz, base, head):
        caminho = mudanca.caminho
        if not caminho.endswith(".py"):
            continue
        if inventario.e_produto_do_backend(caminho) and mudanca.estado != "D":
            produto[caminho] = diferenca.linhas_novas(raiz, base, head, caminho)
        if inventario.e_de_teste(caminho) and mudanca.estado != "A":
            versoes[caminho] = diferenca.ler(raiz, base, caminho)
            if inventario.e_arquivo_de_casos(caminho):
                antigos_.append(caminho)
                alterados.update(_casos_alterados(raiz, head, mudanca, versoes[caminho]))
    return Plano(head, produto, tuple(sorted(antigos_)), alterados, versoes)


class Suite:
    def __init__(self, corrida_, cobertura):
        ruins = {corrida.sem_parametros(caso) for caso, estado in corrida_.estados.items() if estado != "passou"}
        bons = {corrida.sem_parametros(caso) for caso, estado in corrida_.estados.items() if estado == "passou"}
        self.passaram = bons - ruins
        self.cobertura = cobertura
        self._duracao = defaultdict(float)
        for caso, segundos in corrida_.duracoes.items():
            self._duracao[corrida.sem_parametros(caso)] += segundos

    def testes(self, mutante, so_estes=None):
        achados = self.cobertura.testes(mutante.arquivo, mutante.inicio, mutante.fim)
        if not achados:
            _, faltam = self.cobertura.instrucoes(mutante.arquivo)
            if mutante.inicio not in faltam:
                achados = self.cobertura.testes_do_arquivo(mutante.arquivo)
        achados &= self.passaram
        if so_estes is not None:
            achados &= so_estes
        return tuple(sorted(achados))

    def tarefa(self, mutante, limites, confere_importacao, so_estes=None):
        testes = self.testes(mutante, so_estes)
        folga = limites["segundos_por_mutante"] + limites["fator_do_tempo"] * sum(self._duracao[caso] for caso in testes)
        return julgamento.Tarefa(mutante, testes, folga, confere_importacao)


def _fim_da_saida(saida):
    return "\n".join(saida.strip().splitlines()[-LINHAS_DA_SAIDA:])


def _cobertura_das_linhas_novas(plano, cobertura):
    novas, cobertas, faltam = 0, 0, {}
    for caminho, linhas in sorted(plano.produto.items()):
        instrucoes, sem_execucao = cobertura.instrucoes(caminho)
        do_arquivo = linhas & instrucoes
        descobertas = sorted(do_arquivo & sem_execucao)
        novas += len(do_arquivo)
        cobertas += len(do_arquivo) - len(descobertas)
        if descobertas:
            faltam[caminho] = descobertas
    return {"linhas": novas, "cobertas": cobertas, "faltam": faltam}


def _mutantes_das_linhas_novas(pasta, plano):
    achados = []
    for caminho, linhas in sorted(plano.produto.items()):
        fonte = (Path(pasta) / caminho).read_text(encoding="utf-8", errors="replace")
        achados += mutantes.nas_linhas(mutantes.listar(caminho, fonte), linhas)
    return achados


def _mutacao(pasta, plano, suite, bancadas, limites):
    todos = _mutantes_das_linhas_novas(pasta, plano)
    sorteados = sorteio.sortear(todos, limites["teto_de_mutantes"], plano.head)
    importam = {caminho: julgamento.importa(pasta, caminho) for caminho in sorted({m.arquivo for m in sorteados})}
    tarefas = [suite.tarefa(mutante, limites, importam[mutante.arquivo]) for mutante in sorteados]
    resultado = julgamento.placar(bancadas.cada(julgamento.julgar, tarefas))
    return {"achados": len(todos), **resultado}


def _pedidos_das_falhas(falhas):
    por_arquivo = defaultdict(list)
    for caso in falhas:
        por_arquivo[caso.split("::", 1)[0]].append(caso.split("::", 1)[-1])
    return [Pedido(antigos.FALHA, arquivo, ", ".join(casos)) for arquivo, casos in sorted(por_arquivo.items())]


def _linhas_que_os_alterados_cobrem(plano, cobertura, arquivo, alterados):
    cobertas = {linha for linha, testes in cobertura.testes_por_linha(arquivo).items() if not alterados.isdisjoint(testes)}
    return cobertas - plano.produto.get(arquivo, set())


def _candidatos_a_enfraquecimento(pasta, plano, cobertura, alterados):
    achados = []
    for arquivo in cobertura.arquivos():
        if not inventario.e_produto_do_backend(arquivo):
            continue
        linhas = _linhas_que_os_alterados_cobrem(plano, cobertura, arquivo, alterados)
        if linhas:
            fonte = (Path(pasta) / arquivo).read_text(encoding="utf-8", errors="replace")
            achados += mutantes.nas_linhas(mutantes.listar(arquivo, fonte), linhas)
    return achados


def _enfraquecidos(plano, antes, depois, antigas, novas, limites):
    alterados = {caso for caso in antes.passaram if plano.e_alterado(caso)}
    candidatos = _candidatos_a_enfraquecimento(antigas.origem, plano, antes.cobertura, alterados)
    sorteados = sorteio.sortear(candidatos, limites["teto_de_mutantes_do_teste_alterado"], plano.head)
    tarefas_de_antes = [antes.tarefa(mutante, limites, False, alterados) for mutante in sorteados]
    mortos_antes = [j for j in antigas.cada(julgamento.julgar, tarefas_de_antes) if j.estado == julgamento.MORTO]
    tarefas_de_depois = [depois.tarefa(j.mutante, limites, False, alterados) for j in mortos_antes]
    vivos = [j for j in novas.cada(julgamento.julgar, tarefas_de_depois) if j.estado in julgamento.CONTAM_COMO_VIVOS]
    quem_matava = {tarefa.mutante: sorted({caso.split("::", 1)[0] for caso in tarefa.testes}) for tarefa in tarefas_de_antes}
    pedidos = [Pedido(antigos.FRACO, ", ".join(quem_matava[j.mutante]), j.mutante.nome) for j in vivos]
    resumo = {
        "casos_alterados": len(alterados), "candidatos": len(candidatos), "sorteados": len(sorteados),
        "a_main_matava": len(mortos_antes), "a_pr_deixa_viver": len(vivos),
    }
    return pedidos, resumo


def _corrida_que_relata(pasta, alvos, cobertura, o_que):
    feita = corrida.pytest(pasta, alvos, cobertura=cobertura)
    if not feita.relatou or not Path(cobertura).exists():
        raise NaoDeuParaMedir(f"{o_que} não rodou até o fim (código {feita.codigo}):\n{_fim_da_saida(feita.saida)}")
    return feita


def _alvos_na_pr(pasta, plano):
    if plano.produto:
        return [TODOS_OS_TESTES]
    return [arquivo for arquivo in plano.casos_antigos if (Path(pasta) / arquivo).is_file()]


def _corrida_da_pr(pasta, plano, dados):
    alvos = _alvos_na_pr(pasta, plano)
    if not alvos:
        return Suite(corrida.Corrida(corrida.SEM_TESTES, ""), None), corrida.Corrida(corrida.SEM_TESTES, "")
    feita = _corrida_que_relata(pasta, alvos, dados, "a corrida dos testes do backend na PR")
    return Suite(feita, Cobertura(dados, pasta)), feita


def conferir(pasta, plano, limites, trabalho, quantas):
    if not plano.tem_trabalho:
        return {"pedidos": [], "nada_a_conferir": True}
    trabalho = Path(trabalho)
    bancadas = oficina.Bancadas(pasta, trabalho / "pr", quantas)
    bancadas.preparar()
    pasta_antiga, bancadas_antigas = None, None
    if plano.casos_antigos:
        pasta_antiga = oficina.copiar(pasta, trabalho / "antiga")
        oficina.sobrepor(pasta_antiga, plano.versoes_da_main)
        bancadas_antigas = oficina.Bancadas(pasta_antiga, trabalho / "antigas", quantas)
        bancadas_antigas.preparar()
    resultado, pedidos = {}, []
    depois, completa = _corrida_da_pr(pasta, plano, trabalho / "completa.cov")
    resultado["corrida_da_pr"] = {
        "passaram": len(completa.com_estado("passou")), "falharam": completa.com_estado("falhou"), "pulados": completa.com_estado("pulou"),
    }
    if plano.produto:
        resultado["cobertura"] = _cobertura_das_linhas_novas(plano, depois.cobertura)
        resultado["mutacao"] = _mutacao(pasta, plano, depois, bancadas, limites)
    if plano.casos_antigos:
        antiga = _corrida_que_relata(pasta_antiga, list(plano.casos_antigos), trabalho / "antiga.cov", "a versão da main dos testes alterados")
        tambem_na_pr = set(completa.com_estado("falhou"))
        so_na_versao_da_main = [caso for caso in antiga.com_estado("falhou") if caso not in tambem_na_pr]
        pedidos += _pedidos_das_falhas(so_na_versao_da_main)
        resultado["testes_da_main"] = {
            "rodaram": len(antiga.estados), "falharam": so_na_versao_da_main,
            "falham_tambem_na_pr": sorted(tambem_na_pr.intersection(antiga.com_estado("falhou"))),
        }
        if plano.casos_alterados:
            antes = Suite(antiga, Cobertura(trabalho / "antiga.cov", pasta_antiga))
            fracos, resultado["enfraquecimento"] = _enfraquecidos(plano, antes, depois, bancadas_antigas, bancadas, limites)
            pedidos += fracos
    return {**resultado, "pedidos": sorted(pedidos)}
