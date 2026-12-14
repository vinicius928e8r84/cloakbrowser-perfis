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

    def registro_em_dia(self, pr):
        visto = self.registros.get(pr["number"])
        if not visto:
            return False
        head, atualizada, quando = visto
        return head == pr["head"]["sha"] and atualizada == pr["updated_at"] and self.relogio() - quando < REVALIDAR_REGISTRO

    def anotar_registro(self, pr):
        self.registros[pr["number"]] = (pr["head"]["sha"], pr["updated_at"], self.relogio())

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

    def publicar(self, pr, nome, resultado, run):
        sha = pr["head"]["sha"]
        if checks.esta_pronta(run, resultado):
            return
        checks.concluir(self.cliente, sha, nome, run["id"] if run else None, resultado)
        diario.info("PR %s %s: %s", pr["number"], nome, resultado.titulo)

    def conferir_registro(self, pr, run):
        if self.estado.registro_em_dia(pr) and checks.esta_pronta(run):
            return
        resultado = self.operacoes.rodar_registro(pr)
        if resultado.retentar:
            diario.warning("PR %s %s: erro ao ler a PR, tento de novo no próximo ciclo", pr["number"], REGISTRO)
            return
        self.publicar(pr, REGISTRO, resultado, run)
        self.estado.anotar_registro(pr)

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

    def um_ciclo(self):
        prs = self.prs_abertas()
        pendentes = []
        for pr in prs:
            sha = pr["head"]["sha"]
            corridas = checks.corridas_do_commit(self.cliente, sha)
            self.conferir_registro(pr, checks.corrida_nossa(self.cliente, corridas, REGISTRO))
            run = checks.corrida_nossa(self.cliente, corridas, FREIOS)
            if not checks.esta_pronta(run) and self.estado.pode_tentar(sha, FREIOS):
                pendentes.append((pr, run))
        for pr, run in pendentes:
            atual = self.renovar(pr)
            if atual:
                self.conferir_freios(atual, run)
        return len(prs)


def cumprir(cumprimento):
    try:
        return cumprimento.um_ciclo()
    except ErroDaApi as erro:
        diario.warning("a API do GitHub falhou neste ciclo, tento de novo no próximo: %s", erro)
        return 0
