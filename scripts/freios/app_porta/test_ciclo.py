import unittest

from scripts.freios.app_porta import checks
from scripts.freios.app_porta.api import ErroDaApi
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

    def historico(self, nome=None):
        return [r for r in self.servidor.corridas if r["app"]["id"] == APP_ID and (nome is None or r["name"] == nome)]

    def nossas(self, nome=None):
        atuais = {}
        for run in self.historico(nome):
            atuais[(run["name"], run["head_sha"])] = run
        return list(atuais.values())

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

    def test_erro_ao_ler_a_pr_no_registro_publica_failure_marcado_para_tentar_de_novo(self):
        self.abrir()
        self.operacoes.registro = Resultado(False, "erro", "x", retentar=True)
        self.cumprimento.um_ciclo()
        run = self.nossas(REGISTRO)[0]
        self.assertEqual((run["status"], run["conclusion"], run["external_id"]), ("completed", "failure", "retentar"))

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

    def test_comentario_novo_na_pr_refaz_so_o_registro_e_publica_uma_corrida_nova(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "agora falta a prova")
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("registro"), 2)
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        self.assertEqual([r["conclusion"] for r in self.historico(REGISTRO)], ["success", "failure"])
        self.assertEqual(self.nossas(REGISTRO)[0]["conclusion"], "failure")

    def test_registro_igual_ao_publicado_continua_igual(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        antes = [(r["status"], r["conclusion"], r["external_id"], r["output"]) for r in self.nossas(REGISTRO)]
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.cumprimento.um_ciclo()
        self.assertEqual([(r["status"], r["conclusion"], r["external_id"], r["output"]) for r in self.nossas(REGISTRO)], antes)

    def test_revalida_o_registro_de_tempos_em_tempos_mesmo_sem_mudanca(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.avancar(601)
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("registro"), 2)

    def test_corrida_em_andamento_de_um_servico_que_caiu_e_refeita_numa_corrida_nova(self):
        self.abrir()
        self.servidor.corrida(FREIOS, HEAD, status="in_progress", conclusion=None)
        self.cumprimento.um_ciclo()
        self.assertEqual(len(self.historico(FREIOS)), 2)
        corridas = self.nossas(FREIOS)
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

    def test_freios_marcado_para_tentar_de_novo_e_interrompido_continua_pendente(self):
        self.abrir()
        self.operacoes.erro = ErroDeGit("git fetch falhou: sem rede")
        self.cumprimento.um_ciclo()
        marcada = self.nossas(FREIOS)[0]
        self.assertEqual((marcada["conclusion"], marcada["external_id"]), ("failure", "retentar"))
        self.avancar(301)
        self.operacoes.rodar_freios = lambda pr: (_ for _ in ()).throw(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.cumprimento.um_ciclo()
        interrompida = self.nossas(FREIOS)[0]
        self.assertEqual((interrompida["status"], interrompida["id"] > marcada["id"]), ("in_progress", True))
        self.assertFalse(checks.esta_pronta(interrompida))
        self.assertEqual((marcada["status"], marcada["conclusion"], marcada["external_id"]), ("completed", "failure", "retentar"))
        self.operacoes.rodar_freios = lambda pr: Resultado(True, "Freios: tudo certo", "tudo certo")
        self.cumprimento.um_ciclo()
        atual = self.nossas(FREIOS)[0]
        self.assertEqual((atual["status"], atual["conclusion"], atual["external_id"]), ("completed", "success", ""))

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
        self.abrir(2, head=OUTRO)
        self.operacoes.ao_rodar = lambda: self.abrir(2, head="c" * 40)
        self.cumprimento.um_ciclo()
        rodados = [c for c in self.operacoes.chamadas if c[0] == "freios"]
        self.assertEqual([c[1] for c in rodados], [1])
        self.assertEqual(self.nossas(FREIOS)[0]["head_sha"], HEAD)

    def test_falha_da_api_so_adia_o_ciclo(self):
        self.abrir()
        self.servidor.shutdown()
        self.servidor.server_close()
        self.assertEqual(cumprir(self.cumprimento), 0)


class RegistroNaoFicaVerdeVelho(ComCiclo):
    def test_erro_de_leitura_depois_de_um_verde_derruba_o_check_e_a_proxima_leitura_o_refaz(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO)], ["success"])
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.registro = Resultado(False, "Registro da PR: erro ao ler a PR", "HTTP 502", retentar=True)
        for _ in range(5):
            self.cumprimento.um_ciclo()
            self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO)], ["failure"])
        self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "FINDINGS no head")
        self.cumprimento.um_ciclo()
        self.assertEqual([(r["conclusion"], r["external_id"]) for r in self.nossas(REGISTRO)], [("failure", "")])

    def test_excecao_ao_rodar_o_registro_nao_deixa_o_check_em_andamento_nem_verde(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.rodar_registro = lambda pr: (_ for _ in ()).throw(OSError("disco cheio"))
        self.cumprimento.um_ciclo()
        run = self.nossas(REGISTRO)[0]
        self.assertEqual((run["status"], run["conclusion"], run["external_id"]), ("completed", "failure", "retentar"))
        self.assertIn("disco cheio", run["output"]["summary"])

    def test_registro_vira_em_andamento_antes_de_ser_reavaliado(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        vistos = []
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.rodar_registro = lambda pr: vistos.append([r["status"] for r in self.nossas(REGISTRO)]) or Resultado(True, "ok", "ok")
        self.cumprimento.um_ciclo()
        self.assertEqual(vistos, [["in_progress"]])
        self.assertEqual(self.nossas(REGISTRO)[0]["status"], "completed")

    def test_erro_da_api_numa_pr_nao_impede_as_outras_de_serem_reavaliadas(self):
        self.abrir(2, head=OUTRO)
        self.abrir(1)
        self.cumprimento.um_ciclo()
        self.assertEqual({r["head_sha"]: r["conclusion"] for r in self.nossas(REGISTRO)}, {HEAD: "success", OUTRO: "success"})
        self.abrir(2, head=OUTRO, updated_at="2026-12-14T10:30:00Z")
        self.abrir(1, updated_at="2026-12-14T10:30:00Z")
        self.servidor.recusar_head.add(OUTRO)
        self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "FINDINGS")
        for _ in range(3):
            self.cumprimento.um_ciclo()
            self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO) if r["head_sha"] == HEAD], ["failure"])

    def test_registro_de_outra_pr_e_reavaliado_entre_dois_freios_demorados(self):
        self.abrir(1)
        self.abrir(2, head=OUTRO)
        self.abrir(3)
        self.cumprimento.um_ciclo()
        self.abrir(1, head="c" * 40, updated_at="2026-12-14T10:30:00Z")
        self.abrir(3, head="d" * 40, updated_at="2026-12-14T10:30:00Z")
        conferidos = []

        def chegou_a_revisao_ruim():
            conferidos.append([r["conclusion"] for r in self.nossas(REGISTRO) if r["head_sha"] == OUTRO])
            self.abrir(2, head=OUTRO, updated_at="2026-12-14T10:45:00Z")
            self.operacoes.registro = Resultado(False, "Registro da PR: reprovou", "FINDINGS")

        self.operacoes.ao_rodar = chegou_a_revisao_ruim
        self.cumprimento.um_ciclo()
        self.assertEqual(conferidos, [["success"], ["failure"]])

    def test_serie_de_erros_da_api_nos_freios_de_uma_pr_nao_para_as_outras(self):
        self.abrir(2, head=OUTRO)
        self.abrir(1)
        self.servidor.recusar_head.add(OUTRO)
        self.cumprimento.um_ciclo()
        self.assertEqual([r["conclusion"] for r in self.nossas(FREIOS) if r["head_sha"] == HEAD], ["success"])

    def test_excecao_inesperada_no_registro_derruba_o_verde_e_fica_para_tentar_de_novo(self):
        self.abrir()
        self.cumprimento.um_ciclo()
        self.abrir(updated_at="2026-12-14T10:30:00Z")
        self.operacoes.rodar_registro = lambda pr: (_ for _ in ()).throw(ValueError("surpresa"))
        self.cumprimento.um_ciclo()
        run = self.nossas(REGISTRO)[0]
        self.assertEqual((run["status"], run["conclusion"], run["external_id"]), ("completed", "failure", "retentar"))

    def test_erro_da_api_ao_publicar_os_freios_de_uma_pr_nao_para_os_freios_das_outras(self):
        self.abrir(2, head=OUTRO)
        self.abrir(1)
        original = self.cumprimento.conferir_freios
        self.operacoes.registro = Resultado(True, "Registro da PR: ok", "ok")

        def conferir(pr):
            if pr["head"]["sha"] == OUTRO:
                self.servidor.recusar_head.add(OUTRO)
            return original(pr)

        self.cumprimento.conferir_freios = conferir
        self.cumprimento.um_ciclo()
        self.assertEqual([r["conclusion"] for r in self.nossas(FREIOS) if r["head_sha"] == HEAD], ["success"])

    def test_erro_da_api_ao_reavaliar_entre_dois_freios_nao_para_os_freios_seguintes(self):
        self.abrir(2, head=OUTRO)
        self.abrir(1)
        chamadas = []
        original = self.cumprimento.prs_abertas

        def prs_abertas():
            chamadas.append(1)
            if len(chamadas) == 2:
                raise ErroDaApi("o GitHub respondeu 502")
            return original()

        self.cumprimento.prs_abertas = prs_abertas
        rodados = []
        self.cumprimento.conferir_freios = lambda pr: rodados.append(pr["number"])
        self.cumprimento.um_ciclo()
        self.assertEqual(sorted(rodados), [1, 2])


class MesmoHeadEmDuasPrs(ComCiclo):
    def test_duas_prs_abertas_com_o_mesmo_head_reprovam_o_registro_das_duas_e_rodam_os_freios_uma_vez(self):
        self.abrir(1)
        self.abrir(2)
        for _ in range(4):
            self.cumprimento.um_ciclo()
            self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO)], ["failure"])
        self.assertIn("mais de uma PR", self.nossas(REGISTRO)[0]["output"]["title"])
        self.assertEqual(self.operacoes.quantas("freios"), 1)
        self.assertEqual(self.operacoes.quantas("registro"), 0)
        self.assertEqual(len(self.nossas(FREIOS)), 1)

    def test_fechada_a_repetida_o_registro_volta_a_ser_conferido(self):
        self.abrir(1)
        self.abrir(2)
        self.cumprimento.um_ciclo()
        self.servidor.prs[2]["state"] = "closed"
        self.cumprimento.um_ciclo()
        self.assertEqual(self.operacoes.quantas("registro"), 1)
        self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO)], ["success"])

    def test_pr_de_estranho_com_o_mesmo_head_nao_reprova_a_pr_de_quem_escreve(self):
        self.abrir(1)
        self.abrir(2, user={"login": "estranho"}, author_association="NONE")
        self.cumprimento.um_ciclo()
        self.assertEqual([r["conclusion"] for r in self.nossas(REGISTRO)], ["success"])


if __name__ == "__main__":
    unittest.main()
