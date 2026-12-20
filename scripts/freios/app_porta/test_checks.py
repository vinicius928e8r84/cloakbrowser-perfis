import unittest

from scripts.freios.app_porta import checks
from scripts.freios.app_porta.apoio_de_teste import APP_ID, HEAD, ID_DO_ACTIONS, OUTRO, ComOServidor
from scripts.freios.app_porta.checks import Resultado, corrida_nossa, esta_pronta


class Corridas(ComOServidor):
    def test_check_forjado_por_outro_app_com_o_mesmo_nome_nao_conta(self):
        self.servidor.corrida("Freios", HEAD, app=ID_DO_ACTIONS)
        corridas = checks.corridas_do_commit(self.cliente, HEAD)
        self.assertIsNone(corrida_nossa(self.cliente, corridas, "Freios"))

    def test_acha_a_corrida_do_nosso_app_e_ignora_a_do_outro(self):
        self.servidor.corrida("Freios", HEAD, app=ID_DO_ACTIONS)
        nossa = self.servidor.corrida("Freios", HEAD, app=APP_ID)
        corridas = checks.corridas_do_commit(self.cliente, HEAD)
        self.assertEqual(corrida_nossa(self.cliente, corridas, "Freios")["id"], nossa["id"])

    def test_so_as_corridas_do_head_pedido(self):
        self.servidor.corrida("Freios", OUTRO)
        self.assertEqual(checks.corridas_do_commit(self.cliente, HEAD), [])

    def test_pagina_as_corridas_do_commit(self):
        for _ in range(130):
            self.servidor.corrida("ci", HEAD, app=ID_DO_ACTIONS)
        self.assertEqual(len(checks.corridas_do_commit(self.cliente, HEAD)), 130)


class Publicacao(ComOServidor):
    def test_comeca_em_andamento_e_conclui_na_mesma_corrida(self):
        run_id = checks.comecar(self.cliente, HEAD, "Freios")
        checks.concluir(self.cliente, HEAD, "Freios", run_id, Resultado(True, "ok", "tudo certo"))
        corridas = self.servidor.corridas
        self.assertEqual(len(corridas), 1)
        self.assertEqual((corridas[0]["status"], corridas[0]["conclusion"]), ("completed", "success"))
        self.assertEqual(corridas[0]["output"]["summary"], "tudo certo")

    def test_comecar_cria_uma_corrida_nova_e_deixa_a_concluida_como_estava(self):
        antiga = checks.comecar(self.cliente, HEAD, "Freios")
        checks.concluir(self.cliente, HEAD, "Freios", antiga, Resultado(True, "ok", "tudo certo"))
        nova = checks.comecar(self.cliente, HEAD, "Freios")
        self.assertNotEqual(nova, antiga)
        por_id = {run["id"]: run for run in self.servidor.corridas}
        self.assertEqual((por_id[antiga]["status"], por_id[antiga]["conclusion"]), ("completed", "success"))
        self.assertEqual((por_id[nova]["status"], por_id[nova]["conclusion"]), ("in_progress", None))
        corridas = checks.corridas_do_commit(self.cliente, HEAD)
        self.assertEqual(corrida_nossa(self.cliente, corridas, "Freios")["id"], nova)

    def test_github_de_mentira_ignora_status_ao_atualizar_corrida_concluida(self):
        run = self.servidor.corrida("Freios", HEAD, status="completed", conclusion="success")
        self.cliente.pedir("PATCH", f"check-runs/{run['id']}", {"status": "in_progress", "external_id": "x"})
        self.assertEqual((run["status"], run["conclusion"], run["external_id"]), ("completed", "success", "x"))

    def test_falha_vira_failure_e_nunca_neutral_nem_skipped(self):
        checks.concluir(self.cliente, HEAD, "Freios", None, Resultado(False, "não", "x"))
        self.assertEqual(self.servidor.corridas[0]["conclusion"], "failure")

    def test_erro_do_servico_fica_marcado_para_tentar_de_novo(self):
        checks.concluir(self.cliente, HEAD, "Freios", None, Resultado(False, "erro", "x", retentar=True))
        run = self.servidor.corridas[0]
        self.assertEqual(run["conclusion"], "failure")
        self.assertFalse(esta_pronta(run))

    def test_texto_enorme_e_cortado_pelo_comeco(self):
        texto = "inicio" + "x" * 70000 + "fim"
        checks.concluir(self.cliente, HEAD, "Freios", None, Resultado(True, "ok", texto))
        resumo = self.servidor.corridas[0]["output"]["summary"]
        self.assertLessEqual(len(resumo), 65535)
        self.assertTrue(resumo.endswith("fim"))
        self.assertNotIn("inicio", resumo)

    def test_esta_pronta_compara_conclusao_e_texto(self):
        resultado = Resultado(True, "ok", "texto")
        run = {"status": "completed", "conclusion": "success", "external_id": "", "output": {"summary": "texto"}}
        self.assertTrue(esta_pronta(run, resultado))
        self.assertFalse(esta_pronta({**run, "conclusion": "failure"}, resultado))
        self.assertFalse(esta_pronta({**run, "output": {"summary": "outro"}}, resultado))
        self.assertFalse(esta_pronta({**run, "status": "in_progress"}, resultado))
        self.assertFalse(esta_pronta(None))


if __name__ == "__main__":
    unittest.main()
