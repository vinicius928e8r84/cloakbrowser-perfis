from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import evomi_routes


class EvomiTest(TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(evomi_routes.router)
        self.client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50001))
        self.url = "/api/credenciais/evomi/proxies"

    def test_consulta_lista_sem_credenciais(self):
        resposta = httpx.Response(200, json={"success": True, "products": {
            "rpc": {"endpoint": "proxy.example.com", "username": "user", "password": "fake", "balance_mb": 125},
            "static_residential": {"packages": []},
        }}, request=httpx.Request("GET", evomi_routes.API))
        with patch.object(evomi_routes.modelos_da_ia, "chave_do_provedor", return_value="chave-de-teste"):
            with patch.object(evomi_routes.httpx, "get", return_value=resposta) as consulta:
                dados = self.client.get(self.url)
        consulta.assert_called_once_with(evomi_routes.API, headers={"x-apikey": "chave-de-teste"}, params=None, timeout=15)
        self.assertEqual(dados.json(), [{"produto": "rpc", "saldo_mb": 125}])
        self.assertEqual(dados.headers["Cache-Control"], "no-store")

    def test_busca_proxies_no_formato_padrao(self):
        resposta = httpx.Response(
            200, text="http://user:fake@proxy.example.com:1000" + "\n", request=httpx.Request("GET", evomi_routes.API),
        )
        with patch.object(evomi_routes.modelos_da_ia, "chave_do_provedor", return_value="chave-de-teste"):
            with patch.object(evomi_routes.httpx, "get", return_value=resposta) as consulta:
                dados = self.client.post(self.url, json={"produto": "rpc", "protocolo": "http"})
        consulta.assert_called_once_with(
            evomi_routes.API + "/generate", headers={"x-apikey": "chave-de-teste"},
            params={"product": "rpc", "protocol": "http", "amount": 1, "format": 1, "prepend_protocol": "true"}, timeout=15,
        )
        self.assertEqual(dados.json(), {"proxies": ["http://user:fake@proxy.example.com:1000"]})
        self.assertEqual(dados.headers["Cache-Control"], "no-store")

    def test_sem_chave_ou_com_acesso_remoto_nao_consulta_evomi(self):
        with patch.object(evomi_routes.httpx, "get") as consulta:
            with patch.object(evomi_routes.modelos_da_ia, "chave_do_provedor", return_value=None):
                self.assertEqual(self.client.get(self.url).status_code, 409)
                remoto = TestClient(self.client.app, client=("192.0.2.10", 50001))
                self.assertEqual(remoto.get(self.url).status_code, 403)
        consulta.assert_not_called()

    def test_push_usa_socks5_com_sessao_normal_e_filtros_da_localizacao(self):
        from backend.browser_manager import _normalize_proxy

        plano = {"endpoint": "core-residential.evomi.com", "username": "user", "password": "f@ke",
                 "balance_mb": 125, "ports": {"http": 1000, "socks5": 1002}}
        with patch.object(evomi_routes.modelos_da_ia, "chave_do_provedor", return_value="chave-de-teste"):
            with patch.object(evomi_routes, "_produtos", return_value={"rpc": plano}):
                with patch.object(evomi_routes, "token_hex", return_value="abc12345"):
                    dados = self.client.post(self.url + "/push", json={"country": "BR", "city": "São Paulo", "region": ""})
                    travada = self.client.post(self.url + "/push", json={"interromper_na_queda": True})
                    sem_local = self.client.post(self.url + "/push", json={})
        self.assertEqual(dados.status_code, 200)
        proxy = dados.json()["proxy"]
        senha = "f%40ke" + "_session-abc12345_lifetime-1440_mode-quality_country-BR_city-sao.paulo"
        self.assertEqual(proxy, f"socks5://core-residential.evomi.com:1002:user:{senha}")
        self.assertEqual(_normalize_proxy(proxy), f"socks5://user:{senha}@core-residential.evomi.com:1002")
        self.assertTrue(travada.json()["proxy"].endswith("_lockedsession-abc12345_mode-quality"))
        self.assertNotIn("lifetime", travada.json()["proxy"])
        self.assertTrue(sem_local.json()["proxy"].endswith("_lifetime-1440_mode-quality"))
        self.assertEqual(dados.headers["Cache-Control"], "no-store")
