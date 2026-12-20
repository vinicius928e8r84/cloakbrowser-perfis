import base64
import json
import tempfile
import time
import unittest
from pathlib import Path

from scripts.freios.app_porta.apoio_de_teste import APP_ID, chave_de_teste, jwt_confere, sem_base64
from scripts.freios.app_porta.assinatura import ErroDeAssinatura, jwt_do_app


class JwtDoApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()
        cls.chave, cls.publica = chave_de_teste()

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    def test_assinatura_rs256_confere_com_a_chave_publica(self):
        token = jwt_do_app(APP_ID, self.chave)
        self.assertTrue(jwt_confere(token, self.publica, time.time()))

    def test_cabecalho_e_corpo_dizem_o_que_o_github_exige(self):
        token = jwt_do_app(APP_ID, self.chave, agora=1000)
        cabecalho, corpo, _ = token.split(".")
        self.assertEqual(json.loads(sem_base64(cabecalho)), {"alg": "RS256", "typ": "JWT"})
        self.assertEqual(json.loads(sem_base64(corpo)), {"iat": 940, "exp": 1540, "iss": str(APP_ID)})

    def test_vence_antes_dos_dez_minutos_do_limite_do_github(self):
        corpo = json.loads(sem_base64(jwt_do_app(APP_ID, self.chave, agora=5000).split(".")[1]))
        self.assertLess(corpo["exp"] - 5000, 600)
        self.assertLessEqual(corpo["iat"], 5000)

    def test_token_adulterado_nao_confere(self):
        cabecalho, corpo, assinatura = jwt_do_app(APP_ID, self.chave).split(".")
        outro = json.dumps({"iat": 1, "exp": 2**40, "iss": str(APP_ID)}, separators=(",", ":"))
        adulterado = ".".join([cabecalho, sem_codigo(outro), assinatura])
        self.assertFalse(jwt_confere(adulterado, self.publica, time.time()))

    def test_chave_invalida_falha_sem_vazar_o_conteudo(self):
        ruim = Path(self.pasta.name) / "ruim.pem"
        ruim.write_text("SEGREDO-NAO-VAZAR\n", encoding="utf-8")
        with self.assertRaises(ErroDeAssinatura) as contexto:
            jwt_do_app(APP_ID, ruim)
        self.assertNotIn("SEGREDO-NAO-VAZAR", str(contexto.exception))


def sem_codigo(texto):
    return base64.urlsafe_b64encode(texto.encode("utf-8")).rstrip(b"=").decode("ascii")


if __name__ == "__main__":
    unittest.main()
