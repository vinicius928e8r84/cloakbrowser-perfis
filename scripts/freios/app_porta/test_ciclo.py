import unittest

from scripts.freios.app_porta import checks
from scripts.freios.app_porta.apoio_de_teste import APP_ID, HEAD, ID_DO_ACTIONS, OUTRO, ComOServidor, pr_de
from scripts.freios.app_porta.checks import Resultado
from scripts.freios.app_porta.ciclo import FREIOS, REGISTRO, Cumprimento, Estado, cumprir
from scripts.freios.app_porta.espelho import CabecaMudou, ErroDeGit


class OperacoesDeMentira:
    def __init__(self):
        self.chamadas = []
        self.freios = Resultado(True, "Freios: tudo certo", "✓ tudo")
        self.registro = Resultado(True, "Registro da PR: ok", "registro ok")
        self.erro = None
        self.ao_rodar = None

    def rodar_freios(self, pr):
        self.chamadas.append(("freios", pr["number"], pr["head"]["sha"]))
        if self.ao_rodar:
            self.ao_rodar()
        if self.erro:
            raise self.erro
        return self.freios

    def rodar_registro(self, pr):
        self.chamadas.append(("registro", pr["number"], pr["head"]["sha"]))
        return self.registro

    def quantas(self, nome):
        return len([c for c in self.chamadas if c[0] == nome])


class ComCiclo(ComOServidor):
    def setUp(self):
        super().setUp()
        self.relogio = [1000.0]
        self.operacoes = OperacoesDeMentira()
        self.estado = Estado(relogio=lambda: self.relogio[0])
        self.cumprimento = Cumprimento(self.cliente, self.operacoes, self.estado, ["dependabot[bot]"])

    def abrir(self, numero=1, head=HEAD, **campos):
        self.servidor.prs[numero] = pr_de(numero, head, **campos)
        return self.servidor.prs[numero]

    def nossas(self, nome=None):
        return [r for r in self.servidor.corridas if r["app"]["id"] == APP_ID and (nome is None or r["name"] == nome)]

    def avancar(self, segundos):
        self.relogio[0] += segundos


class QuemEntra(ComCiclo):
    def test_pr_do_colaborador_contra_a_main_recebe_os_dois_checks(self):
        self.abrir()
        self.assertEqual(self.cumprimento.um_ciclo(), 1)
        self.assertEqual({r["name"]: r["conclusion"] for r in self.nossas()}, {REGISTRO: "success", FREIOS: "success"})

    def test_pr_de_quem_nao_escreve_no_repositorio_nao_roda_nada(self):
        self.abrir(user={"login": "estranho"}, author_association="NONE")
        self.assertEqual(self.cumprimento.um_ciclo(), 0)
        self.assertEqual(self.operacoes.chamadas, [])
        self.assertEqual(self.servidor.corridas, [])

    def test_pr_do_dependabot_entra_pelo_login_da_lista_da_main(self):
        self.abrir(user={"login": "dependabot[bot]"}, author_association="CONTRIBUTOR")
        self.assertEqual(self.cumprimento.um_ciclo(), 1)

    def test_pr_contra_outro_ramo_nao_roda_nada(self):
        self.abrir(base={"ref": "outro"})
        self.assertEqual(self.cumprimento.um_ciclo(), 0)
        self.assertEqual(self.operacoes.chamadas, [])

    def test_pr_fechada_nao_roda_nada(self):
        self.abrir(state="closed")
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.chamadas, [])


class Conclusoes(ComCiclo):
    def test_freios_reprovado_publica_failure_com_o_texto(self):
        self.abrir()
        self.operacoes.freios = Resultado(False, "Freios: reprovou", "✗ tamanho: arquivo grande")
        self.cumprimento.um_ciclo()
        run = self.nossas(FREIOS)[0]
        self.assertEqual(run["conclusion"], "failure")
        self.assertIn("arquivo grande", run["output"]["summary"])

    def test_registro_reprovado_nao_impede_os_freios_de_rodar(self):
        self.abrir()
        self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "falta a revisão")
        self.cumprimento.um_ciclo()
        self.assertEqual(self.nossas(REGISTRO)[0]["conclusion"], "failure")
        self.assertEqual(self.nossas(FREIOS)[0]["conclusion"], "success")

    def test_erro_ao_ler_a_pr_no_registro_nao_publica_nada(self):
        self.abrir()
        self.operacoes.registro = Resultado(False, "erro", "x", retentar=True)
        self.cumprimento.um_ciclo()
        self.assertEqual(self.nossas(REGISTRO), [])

    def test_check_verde_forjado_por_outro_app_nao_dispensa_os_nossos(self):
        self.abrir()
        self.servidor.corrida(FREIOS, HEAD, app=ID_DO_ACTIONS)
        self.servidor.corrida(REGISTRO, HEAD, app=ID_DO_ACTIONS)
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        self.assertEqual(self.operacoes.quantas("registro"), 1)
        self.assertEqual(len(self.nossas()), 2)


class Repeticao(ComCiclo):
    def test_segundo_ciclo_sem_novidade_nao_roda_nem_publica_de_novo(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        escritas = len(self.servidor.chamadas("POST", "/repos")) + len(self.servidor.chamadas("PATCH", "/repos"))
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        self.assertEqual(self.operacoes.quantas("registro"), 1)
        depois = len(self.servidor.chamadas("POST", "/repos")) + len(self.servidor.chamadas("PATCH", "/repos"))
        self.assertEqual(escritas, depois)

    def test_commit_novo_refaz_os_dois_checks_no_head_novo(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.abrir(head=OUTRO, updated_at="2026-12-14T11:00:00Z")
        self.cumprimento.um_ciclo()
        self.assertEqual([c[2] for c in self.operacoes.chamadas if c[0] == "freios"], [HEAD, OUTRO])
        self.assertEqual({r["head_sha"] for r in self.nossas(FREIOS)}, {HEAD, OUTRO})

    def test_comentario_novo_na_pr_refaz_so_o_registro_e_atualiza_a_mesma_corrida(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "agora falta a prova")
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("registro"), 2)
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        corridas = self.nossas(REGISTRO)
        self.assertEqual(len(corridas), 1)
        self.assertEqual(corridas[0]["conclusion"], "failure")

    def test_registro_igual_ao_publicado_nao_escreve_de_novo(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        antes = len(self.servidor.chamadas("PATCH", "/repos"))
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.cumprimento.um_ciclo()
        self.assertEqual(len(self.servidor.chamadas("PATCH", "/repos")), antes)

    def test_revalida_o_registro_de_tempos_em_tempos_mesmo_sem_mudanca(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.avancar(601)
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("registro"), 2)

    def test_corrida_em_andamento_de_um_servico_que_caiu_e_refeita_na_mesma_corrida(self):
        self.abrir()
        self.servidor.corrida(FREIOS, HEAD, status="in_progress", conclusion=None)
        self.cumprimento.um_ciclo()
        corridas = self.nossas(FREIOS)
        self.assertEqual(len(corridas), 1)
        self.assertEqual((corridas[0]["status"], corridas[0]["conclusion"]), ("completed", "success"))


class Falhas(ComCiclo):
    def test_erro_do_servico_publica_failure_marcado_e_espera_antes_de_tentar_de_novo(self):
        self.abrir()
        self.operacoes.erro = ErroDeGit("git fetch falhou: sem rede")
        self.cumprimento.um_ciclo()
        run = self.nossas(FREIOS)[0]
        self.assertEqual(run["conclusion"], "failure")
        self.assertFalse(checks.esta_pronta(run))
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        self.avancar(301)
        self.operacoes.erro = None
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("freios"), 2)
        self.assertEqual(self.nossas(FREIOS)[0]["conclusion"], "success")
        self.assertEqual(len(self.nossas(FREIOS)), 1)

    def test_excecao_inesperada_nao_derruba_o_ciclo_e_fica_como_failure(self):
        self.abrir()
        self.operacoes.erro = ValueError("surpresa")
        self.cumprimento.um_ciclo()
        run = self.nossas(FREIOS)[0]
        self.assertEqual(run["conclusion"], "failure")
        self.assertIn("surpresa", run["output"]["summary"])

    def test_head_que_mudou_durante_a_leitura_nao_publica_verde(self):
        self.abrir()
        self.operacoes.erro = CabecaMudou("mudou")
        self.cumprimento.um_ciclo()
        self.assertEqual(self.nossas(FREIOS)[0]["conclusion"], "failure")

    def test_pr_que_mudou_de_head_antes_dos_freios_pula_o_head_velho(self):
        self.abrir(1)
        self.abrir(2)
        self.operacoes.ao_rodar = lambda: self.abrir(2, head=OUTRO)
        self.cumprimento.um_ciclo()
        rodados = [c for c in self.operacoes.chamadas if c[0] == "freios"]
        self.assertEqual([c[1] for c in rodados], [1])
        self.assertEqual(self.nossas(FREIOS)[0]["head_sha"], HEAD)

    def test_falha_da_api_so_adia_o_ciclo(self):
        self.abrir()
        self.servidor.shutdown()
        self.servidor.server_close()
        self.assertEqual(cumprir(self.cumprimento), 0)


if __name__ == "__main__":
    unittest.main()
