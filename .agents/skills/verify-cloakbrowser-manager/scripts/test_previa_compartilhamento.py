import unittest
from pathlib import Path

from starlette.applications import Starlette
from starlette.testclient import TestClient

from previa_compartilhamento import instalar


class PermissoesDaPrevia(unittest.TestCase):
    def setUp(self):
        self.conta = {"papel": "admin", "virtual": False, "ativo": True, "id": "exemplo"}
        app = Starlette()
        instalar(app, lambda request: self.conta, Path(__file__).parent)
        self.cliente = TestClient(app)
        self.addCleanup(self.cliente.close)

    def test_pro_so_recebe_seu_resumo(self):
        resposta = self.cliente.get("/api/previa/conta?papel=fundador&conta=outra")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            resposta.json(),
            {
                "conta": "exemplo",
                "papel": "admin",
                "usado": 2.4,
                "limite": 10,
                "versoes": 12,
            },
        )
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        self.assertEqual(self.cliente.get("/api/previa/servidor?papel=fundador").status_code, 403)

    def test_servidor_so_para_fundador_ativo(self):
        self.conta["papel"] = "fundador"
        self.assertEqual(self.cliente.get("/api/previa/servidor").json()["endereco"], "servidor.interno")
        for alteracao in ({"ativo": False}, {"virtual": True}):
            self.conta.update(ativo=True, virtual=False)
            self.conta.update(alteracao)
            for rota in ("/api/previa/conta", "/api/previa/servidor"):
                self.assertEqual(self.cliente.get(rota).status_code, 401)
        self.conta = None
        self.assertEqual(self.cliente.get("/api/previa/servidor").status_code, 401)

    def test_bloqueia_operacoes_do_manager_nas_duas_visoes(self):
        for papel in ("admin", "fundador"):
            self.conta["papel"] = papel
            for rota in ("servidor", "entrada/folha", "versao-combinada"):
                self.assertEqual(self.cliente.get("/api/" + rota).status_code, 403)
            for rota in ("servidor/testar-conexao", "compartilhamento/folha", "atualizacao/conferir"):
                self.assertEqual(self.cliente.post("/api/" + rota).status_code, 403)
            self.assertEqual(self.cliente.put("/api/atualizacao").status_code, 403)
            self.assertEqual(self.cliente.get("/api/atualizacao").json()["ligado"], False)
