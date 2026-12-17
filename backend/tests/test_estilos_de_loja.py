from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import database
from backend import estilos_de_loja
from backend import estilos_de_loja_routes as rotas_estilos
from backend import loja_geracao_routes as rotas_geracao
from backend import loja_infoprodutos as info
from backend.informacoes_usuario_routes import InformacoesUsuario, StoreGeneration, StoreInfo

PERFIL = "7e1a8f5e-3a03-4a7f-9b0b-6e9d3f2a1c11"


def dados_da_loja() -> InformacoesUsuario:
    return InformacoesUsuario(store_generation=StoreGeneration(
        enabled=True, platform="shopify", category="info", format="checkout",
        store_info=StoreInfo(store_theme="premium", brand="Marca de teste", use_default_products=True),
    ))


class EstilosDeLojaTest(TestCase):
    def setUp(self):
        self.temporario = TemporaryDirectory()
        self.raiz_dados = Path(self.temporario.name)
        self.ambiente = patch.object(database, "DATA_DIR", self.raiz_dados)
        self.ambiente.start()
        self.addCleanup(self.ambiente.stop)
        self.addCleanup(self.temporario.cleanup)

    def _app(self):
        app = FastAPI()
        app.include_router(rotas_estilos.router)
        app.include_router(rotas_geracao.router)
        return TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50001))

    def _gerar_estado_pronto(self, dados: InformacoesUsuario) -> str:
        raiz = rotas_geracao._raiz(PERFIL)
        raiz.mkdir(parents=True, exist_ok=True)
        _, _, _, _, referencia = rotas_geracao._impressao(dados, raiz)
        info.gravar_json(raiz / "estado.json", {
            "etapa": "ready", "shopify": "pronto", "referencia": referencia,
            "destino": "loja-teste.myshopify.com",
        })
        return referencia

    def test_assinatura_ignora_o_rotulo_do_tema_e_muda_com_o_conteudo(self):
        loja = dados_da_loja().store_generation.store_info
        uma = estilos_de_loja.assinatura("shopify", "info", "checkout", loja)
        outra = estilos_de_loja.assinatura("shopify", "info", "checkout", loja.model_copy(update={"store_theme": "padrao"}))
        self.assertEqual(uma, outra)
        mudada = estilos_de_loja.assinatura(
            "shopify", "info", "checkout", loja.model_copy(update={"brand": "Outra marca"}),
        )
        self.assertNotEqual(uma, mudada)
        self.assertNotEqual(uma, estilos_de_loja.assinatura(
            "shopify", "nutra", "checkout", loja,
        ))

    def test_guarda_lista_e_rejeita_nome_repetido(self):
        loja = dados_da_loja().store_generation.store_info
        criado = estilos_de_loja.cadastrar(" Meu estilo ", "shopify", "info", "checkout", loja)
        self.assertEqual(criado.nome, "Meu estilo")
        self.assertEqual([estilo.id for estilo in estilos_de_loja.listar()], [criado.id])
        with self.assertRaises(estilos_de_loja.NomeDeEstiloRepetido):
            estilos_de_loja.cadastrar("meu estilo", "shopify", "info", "checkout", loja)
        self.assertTrue(estilos_de_loja.cadastrado("shopify", "info", "checkout", loja))

    def test_cadastra_pela_rota_da_loja_gerada_e_marca_a_situacao(self):
        cliente = self._app()
        dados = dados_da_loja()
        self._gerar_estado_pronto(dados)
        rota = f"/api/profiles/{PERFIL}/store-generation"
        with (
            patch.object(rotas_estilos, "conta_local"),
            patch.object(rotas_estilos, "carregar", return_value=dados),
            patch.object(rotas_geracao, "conta_local"),
            patch.object(rotas_geracao, "carregar", return_value=dados),
        ):
            resposta = cliente.post(rota + "/estilo", json={"nome": "Meu estilo"})
            self.assertEqual(resposta.status_code, 201, resposta.text)
            self.assertEqual(resposta.json()["nome"], "Meu estilo")
            self.assertEqual(resposta.json()["store_info"]["store_theme"], "premium")

            situacao = cliente.get(rota).json()
            self.assertEqual(situacao["etapa"], "ready")
            self.assertFalse(situacao["desatualizada"])
            self.assertTrue(situacao["estilo_cadastrado"])

            repetido = cliente.post(rota + "/estilo", json={"nome": "Meu estilo"})
            self.assertEqual(repetido.status_code, 409)

            listagem = cliente.get("/api/estilos-de-loja").json()["estilos"]
            self.assertEqual([estilo["nome"] for estilo in listagem], ["Meu estilo"])

    def test_editar_a_loja_mostra_desatualizada_e_impede_cadastrar_o_estilo_antigo(self):
        cliente = self._app()
        dados = dados_da_loja()
        self._gerar_estado_pronto(dados)
        rota = f"/api/profiles/{PERFIL}/store-generation"
        with (
            patch.object(rotas_estilos, "conta_local"),
            patch.object(rotas_estilos, "carregar", return_value=dados),
            patch.object(rotas_geracao, "conta_local"),
            patch.object(rotas_geracao, "carregar", return_value=dados),
        ):
            self.assertEqual(cliente.post(rota + "/estilo", json={"nome": "Meu estilo"}).status_code, 201)
            dados.store_generation.store_info.brand = "Outra marca"
            alterada = cliente.get(rota).json()
            self.assertTrue(alterada["desatualizada"])
            self.assertFalse(alterada["estilo_cadastrado"])
            recusado = cliente.post(rota + "/estilo", json={"nome": "Outro estilo"})
            self.assertEqual(recusado.status_code, 409)
            self.assertIn("Atualize a loja", recusado.json()["detail"])

    def test_nao_cadastra_sem_loja_gerada(self):
        cliente = self._app()
        dados = dados_da_loja()
        rota = f"/api/profiles/{PERFIL}/store-generation"
        with (
            patch.object(rotas_estilos, "conta_local"),
            patch.object(rotas_estilos, "carregar", return_value=dados),
        ):
            resposta = cliente.post(rota + "/estilo", json={"nome": "Meu estilo"})
        self.assertEqual(resposta.status_code, 409)
        self.assertIn("Gere a loja", resposta.json()["detail"])
        self.assertEqual(estilos_de_loja.listar(), [])
