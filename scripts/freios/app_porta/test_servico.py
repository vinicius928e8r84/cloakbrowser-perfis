import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.freios.app_porta import servico
from scripts.freios.app_porta.conferencia import conferir_instalacao
from scripts.freios.app_porta.apoio_de_git import RemotoDeMentira, git
from scripts.freios.app_porta.apoio_de_teste import APP_ID, HEAD, REPO, ComOServidor, pr_de
from scripts.freios.app_porta.configuracao import PERMISSOES_DO_APP
from scripts.freios.app_porta.test_operacoes import BASE

LIMITES = json.dumps({"autoria": {"por_ramo": [{"autor_da_pr": "dependabot[bot]"}]}})


class Conferir(ComOServidor):
    def conferir(self):
        saida = io.StringIO()
        codigo = conferir_instalacao(self.config, self.cliente, saida.write)
        return codigo, saida.getvalue()

    def test_tudo_certo_sai_zero(self):
        self.servidor.prs[1] = pr_de(1)
        codigo, texto = self.conferir()
        self.assertEqual(codigo, 0, texto)
        self.assertIn("tudo certo", texto)

    def test_app_com_permissao_a_mais_e_apontado(self):
        self.servidor.permissoes_do_app = {**PERMISSOES_DO_APP, "contents": "write"}
        codigo, texto = self.conferir()
        self.assertEqual(codigo, 1)
        self.assertIn("✗ as permissões do App", texto)

    def test_app_com_webhook_de_evento_e_apontado(self):
        self.servidor.eventos = ["push"]
        self.assertEqual(self.conferir()[0], 1)

    def test_instalacao_em_todos_os_repositorios_e_apontada(self):
        self.servidor.selecao = "all"
        codigo, texto = self.conferir()
        self.assertEqual(codigo, 1)
        self.assertIn("Only select repositories", texto)

    def test_chave_de_outro_app_e_apontada(self):
        self.servidor.rotas[0] = (self.servidor.rotas[0][0], ("GET", lambda h, *a: h.enviar(200, {"id": 1, "slug": "x", "permissions": {}, "events": []})))
        codigo, texto = self.conferir()
        self.assertEqual(codigo, 1)
        self.assertIn(f"configuração diz {APP_ID}", texto)

    def test_chave_que_o_github_recusa_vira_falha_legivel_e_nao_traceback(self):
        self.servidor.publica = Path(__file__)
        codigo, texto = self.conferir()
        self.assertEqual(codigo, 1)
        self.assertIn("✗", texto)


class DeFimAFim(ComOServidor):
    def setUp(self):
        super().setUp()
        self.raiz = tempfile.TemporaryDirectory()
        self.addCleanup(self.raiz.cleanup)
        raiz = Path(self.raiz.name)
        self.remoto = RemotoDeMentira(raiz)
        self.remoto.commit_na_main({**BASE, "scripts/freios/limites.json": LIMITES})
        self.arquivo = raiz / "config.json"
        self.dados = {
            "app_id": APP_ID,
            "repositorio": REPO,
            "chave": str(self.chave),
            "trabalho": str(raiz / "trabalho"),
            "api_url": self.servidor.url,
            "git_url": str(self.remoto.bare),
        }
        self.arquivo.write_text(json.dumps(self.dados), encoding="utf-8")
        self.env = {"PORTEIRO_APP_CONFIG": str(self.arquivo)}
        patcher = mock.patch("scripts.freios.app_porta.ferramentas.Ferramentas.garantir", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def nossas(self):
        return [r for r in self.servidor.corridas if r["app"]["id"] == APP_ID]

    def test_um_ciclo_clona_a_main_e_publica_os_dois_checks_da_pr(self):
        head = self.remoto.abrir_pr(4, {"x.txt": "1\n"})
        self.servidor.prs[4] = pr_de(4, head)
        self.assertEqual(servico.principal(["uma-vez"], self.env), 0)
        self.assertEqual({r["name"]: r["head_sha"] for r in self.nossas()}, {"Freios": head, "Registro da PR": head})
        freios = next(r for r in self.nossas() if r["name"] == "Freios")
        self.assertEqual(freios["conclusion"], "success")
        self.assertIn("ramo=pi/tarefa-4", freios["output"]["summary"])

    def test_pr_de_estranho_nao_gera_nenhum_check_nem_baixa_o_codigo_dela(self):
        head = self.remoto.abrir_pr(4, {"x.txt": "1\n"})
        self.servidor.prs[4] = pr_de(4, head, user={"login": "estranho"}, author_association="NONE")
        self.assertEqual(servico.principal(["uma-vez"], self.env), 0)
        self.assertEqual(self.nossas(), [])
        self.assertFalse((Path(self.dados["trabalho"]) / "pr").exists())

    def test_servico_que_mudou_na_main_sai_para_o_systemd_subir_a_versao_nova(self):
        porta = Path(self.dados["trabalho"]) / "porta"
        porta.parent.mkdir(parents=True)
        git(porta.parent, "clone", "-q", str(self.remoto.bare), str(porta))
        self.remoto.commit_na_main({"scripts/freios/app_porta/servico.py": "v2\n"})
        self.servidor.prs[4] = pr_de(4, HEAD)
        relogio = mock.Mock()
        relogio.sleep.side_effect = AssertionError("não devia esperar")
        with mock.patch.object(servico, "time", relogio):
            self.assertEqual(servico.principal(["rodar"], self.env), 0)
        self.assertEqual(self.nossas(), [])

    def test_dois_servicos_na_mesma_pasta_nao_convivem(self):
        trabalho = Path(self.dados["trabalho"])
        primeira = servico.trancar(trabalho)
        self.addCleanup(primeira.close)
        self.assertIsNone(servico.trancar(trabalho))

    def test_configuracao_ruim_sai_com_codigo_proprio_e_sem_traceback(self):
        self.arquivo.write_text("{", encoding="utf-8")
        self.assertEqual(servico.principal(["uma-vez"], self.env), servico.SAIDA_DE_CONFIGURACAO)


if __name__ == "__main__":
    unittest.main()
