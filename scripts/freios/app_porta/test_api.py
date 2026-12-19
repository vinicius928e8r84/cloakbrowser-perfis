import tempfile
import unittest
from datetime import timedelta

from scripts.freios.app_porta.api import ClienteApp, ErroDaApi
from scripts.freios.app_porta.apoio_de_teste import ComOServidor, chave_de_teste, configuracao_de, pr_de
from scripts.freios.app_porta.configuracao import PERMISSOES_DO_REGISTRO


class Token(ComOServidor):
    def test_troca_o_jwt_por_um_token_da_instalacao_so_deste_repositorio(self):
        token = self.cliente.token()
        self.assertTrue(token.startswith("ghs_"))
        pedido = self.servidor.chamadas("POST", "/app/installations/")[0]
        self.assertEqual(pedido[2]["repositories"], ["repo"])
        self.assertEqual(pedido[2]["permissions"], {"checks": "write", "actions": "read", "pull_requests": "read", "contents": "read"})

    def test_pede_so_o_que_cada_uso_precisa(self):
        self.cliente.token(PERMISSOES_DO_REGISTRO)
        pedido = self.servidor.chamadas("POST", "/app/installations/")[0]
        self.assertEqual(pedido[2]["permissions"], {"pull_requests": "read", "checks": "read", "contents": "read", "actions": "read"})

    def test_reaproveita_o_token_ate_perto_de_vencer(self):
        primeiro = self.cliente.token()
        self.assertEqual(self.cliente.token(), primeiro)
        self.assertEqual(len(self.servidor.chamadas("POST", "/app/installations/")), 1)

    def test_renova_o_token_perto_de_vencer(self):
        self.servidor.validade = timedelta(minutes=2)
        primeiro = self.cliente.token()
        self.assertNotEqual(self.cliente.token(), primeiro)

    def test_um_token_para_cada_conjunto_de_permissoes(self):
        self.assertNotEqual(self.cliente.token(), self.cliente.token(PERMISSOES_DO_REGISTRO))

    def test_descobre_a_instalacao_pelo_repositorio(self):
        self.assertEqual(self.cliente.id_da_instalacao(), 777)

    def test_chave_que_o_github_nao_conhece_vira_erro_da_api(self):
        outra = tempfile.TemporaryDirectory()
        self.addCleanup(outra.cleanup)
        chave, _ = chave_de_teste("outra")
        cliente = ClienteApp(configuracao_de(self.pasta.name, chave, self.servidor.url))
        with self.assertRaises(ErroDaApi) as contexto:
            cliente.token()
        self.assertEqual(contexto.exception.status, 401)


class Pedidos(ComOServidor):
    def test_pagina_ate_acabar(self):
        for numero in range(1, 251):
            self.servidor.prs[numero] = pr_de(numero)
        self.assertEqual(len(self.cliente.todas("pulls?state=open")), 250)
        self.assertEqual(len(self.servidor.chamadas("GET", f"/repos/{self.config.repositorio}/pulls")), 3)

    def test_erro_http_vira_erro_da_api_com_o_status(self):
        with self.assertRaises(ErroDaApi) as contexto:
            self.cliente.pedir("GET", "pulls/999")
        self.assertEqual(contexto.exception.status, 404)

    def test_servidor_fora_do_ar_vira_erro_da_api(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        with self.assertRaises(ErroDaApi):
            self.cliente.pedir("GET", "pulls/1")

    def test_o_token_nao_aparece_na_mensagem_de_erro(self):
        with self.assertRaises(ErroDaApi) as contexto:
            self.cliente.pedir("GET", "pulls/999")
        self.assertNotIn(self.cliente.token(), str(contexto.exception))

    def test_token_com_permissao_de_leitura_nao_escreve_check(self):
        with self.assertRaises(ErroDaApi) as contexto:
            self.cliente.pedir("POST", "check-runs", {"name": "x", "head_sha": "a" * 40}, permissoes=PERMISSOES_DO_REGISTRO)
        self.assertEqual(contexto.exception.status, 403)


if __name__ == "__main__":
    unittest.main()
