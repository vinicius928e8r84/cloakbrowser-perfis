import logging
import time

from scripts.freios.app_porta import checks
from scripts.freios.app_porta.api import ErroDaApi
from scripts.freios.app_porta.checks import Resultado
from scripts.freios.app_porta.configuracao import ESPERA_APOS_ERRO, QUEM_PODE_ABRIR, REVALIDAR_REGISTRO
from scripts.freios.app_porta.espelho import CabecaMudou, ErroDeGit

REGISTRO = "Registro da PR"
FREIOS = "Freios"
BASE = "main"
diario = logging.getLogger("porta")


class Estado:
    def __init__(self, relogio=time.time):
        self.relogio = relogio
        self.registros = {}
        self.tentativas = {}

    def registro_em_dia(self, pr, outras=()):
        visto = self.registros.get(pr["number"])
        if not visto:
            return False
        head, atualizada, quando, com_o_mesmo_head = visto
        mesma_leitura = head == pr["head"]["sha"] and atualizada == pr["updated_at"] and com_o_mesmo_head == tuple(outras)
        return mesma_leitura and self.relogio() - quando < REVALIDAR_REGISTRO

    def anotar_registro(self, pr, outras=()):
        self.registros[pr["number"]] = (pr["head"]["sha"], pr["updated_at"], self.relogio(), tuple(outras))

    def pode_tentar(self, sha, nome):
        ultima = self.tentativas.get((sha, nome))
        return ultima is None or self.relogio() - ultima >= ESPERA_APOS_ERRO

    def anotar_erro(self, sha, nome):
        self.tentativas[(sha, nome)] = self.relogio()


class Cumprimento:
    def __init__(self, cliente, operacoes, estado, autores_extras=()):
        self.cliente = cliente
        self.operacoes = operacoes
        self.estado = estado
        self.autores_extras = set(autores_extras)

    def vale_para_a_porta(self, pr):
        if (pr.get("base") or {}).get("ref") != BASE:
            return False
        autor = (pr.get("user") or {}).get("login")
        return pr.get("author_association") in QUEM_PODE_ABRIR or autor in self.autores_extras

    def prs_abertas(self):
        todas = self.cliente.todas(f"pulls?state=open&base={BASE}")
        return [pr for pr in todas if self.vale_para_a_porta(pr)]

    def registro_de(self, pr, outras):
        if outras:
            lista = ", ".join(f"#{numero}" for numero in outras)
            return Resultado(
                False,
                "Registro da PR: o mesmo head está em mais de uma PR aberta",
                f"A PR #{pr['number']} tem o mesmo head que {lista}. Os checks valem por commit e não dizem de qual PR são: "
                "feche as PRs repetidas e deixe só uma aberta para este head.",
            )
        try:
            return self.operacoes.rodar_registro(pr)
        except (ErroDeGit, OSError) as erro:
            return Resultado(False, "Erro do serviço ao rodar o registro", str(erro), retentar=True)
        except Exception as erro:
            diario.exception("PR %s: erro inesperado no registro", pr["number"])
            return Resultado(False, "Erro inesperado do serviço ao rodar o registro", f"{type(erro).__name__}: {erro}", retentar=True)

    def conferir_registro(self, pr, run, outras=()):
        if self.estado.registro_em_dia(pr, outras) and checks.esta_pronta(run):
            return
        sha = pr["head"]["sha"]
        run_id = checks.comecar(self.cliente, sha, REGISTRO, run)
        resultado = self.registro_de(pr, outras)
        if resultado.retentar:
            diario.warning("PR %s %s: erro ao ler a PR, o check fica failure e o próximo ciclo tenta de novo", pr["number"], REGISTRO)
        checks.concluir(self.cliente, sha, REGISTRO, run_id, resultado)
        diario.info("PR %s %s: %s", pr["number"], REGISTRO, resultado.titulo)
        if not resultado.retentar:
            self.estado.anotar_registro(pr, outras)

    def renovar(self, pr):
        atual = self.cliente.pedir("GET", f"pulls/{pr['number']}")
        mudou = atual["state"] != "open" or atual["head"]["sha"] != pr["head"]["sha"]
        return None if mudou else pr

    def rodar_freios(self, pr):
        try:
            return self.operacoes.rodar_freios(pr)
        except CabecaMudou:
            diario.info("PR %s: o head mudou durante a leitura, o próximo ciclo refaz", pr["number"])
            return Resultado(False, "O head da PR mudou antes dos freios rodarem", "Um commit novo chegou; os freios rodam de novo nele.", retentar=True)
        except (ErroDeGit, OSError) as erro:
            return Resultado(False, "Erro do serviço ao rodar os freios", str(erro), retentar=True)
        except Exception as erro:
            diario.exception("PR %s: erro inesperado nos freios", pr["number"])
            return Resultado(False, "Erro inesperado do serviço ao rodar os freios", f"{type(erro).__name__}: {erro}", retentar=True)

    def conferir_freios(self, pr, run):
        sha = pr["head"]["sha"]
        run_id = checks.comecar(self.cliente, sha, FREIOS, run)
        resultado = self.rodar_freios(pr)
        if resultado.retentar:
            self.estado.anotar_erro(sha, FREIOS)
        checks.concluir(self.cliente, sha, FREIOS, run_id, resultado)
        diario.info("PR %s %s: %s", pr["number"], FREIOS, resultado.titulo)

    def conferir_registros(self, prs):
        por_head = {}
        for pr in prs:
            por_head.setdefault(pr["head"]["sha"], []).append(pr["number"])
        pendentes = {}
        for pr in prs:
            sha = pr["head"]["sha"]
            outras = tuple(sorted(numero for numero in por_head[sha] if numero != pr["number"]))
            try:
                corridas = checks.corridas_do_commit(self.cliente, sha)
                self.conferir_registro(pr, checks.corrida_nossa(self.cliente, corridas, REGISTRO), outras)
                run = checks.corrida_nossa(self.cliente, corridas, FREIOS)
            except ErroDaApi as erro:
                diario.warning("PR %s: a API do GitHub falhou, as outras PRs seguem e esta é refeita no próximo ciclo: %s", pr["number"], erro)
                continue
            if sha not in pendentes and not checks.esta_pronta(run) and self.estado.pode_tentar(sha, FREIOS):
                pendentes[sha] = (pr, run)
        return list(pendentes.values())

    def reavaliar_registros(self):
        try:
            self.conferir_registros(self.prs_abertas())
        except ErroDaApi as erro:
            diario.warning("não consegui reavaliar os registros entre dois freios, o próximo ciclo refaz: %s", erro)

    def rodar_pendentes(self, pendentes):
        for posicao, (pr, run) in enumerate(pendentes):
            if posicao:
                self.reavaliar_registros()
            try:
                atual = self.renovar(pr)
                if atual:
                    self.conferir_freios(atual, run)
            except ErroDaApi as erro:
                diario.warning("PR %s: a API do GitHub falhou nos freios, o próximo ciclo tenta de novo: %s", pr["number"], erro)

    def um_ciclo(self):
        prs = self.prs_abertas()
        self.rodar_pendentes(self.conferir_registros(prs))
        return len(prs)


def cumprir(cumprimento):
    try:
        return cumprimento.um_ciclo()
    except ErroDaApi as erro:
        diario.warning("a API do GitHub falhou neste ciclo, tento de novo no próximo: %s", erro)
        return 0
