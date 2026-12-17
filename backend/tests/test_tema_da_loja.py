from unittest import TestCase

from backend.informacoes_usuario_routes import InformacoesUsuario


class TemaDaLojaTest(TestCase):
    def test_guarda_o_tema_escolhido_no_store_info(self):
        dados = InformacoesUsuario.model_validate({"store_generation": {
            "enabled": True, "platform": "shopify", "category": "info", "format": "checkout",
            "store_info": {"store_theme": "premium"},
        }})
        self.assertEqual(dados.store_generation.store_info.store_theme, "premium")
        self.assertIn('"store_theme":"premium"', dados.model_dump_json(exclude_none=True))
