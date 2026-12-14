import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.freios.app_porta.configuracao import ErroDeConfiguracao, carregar, caminho_do_arquivo


class Configuracao(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.raiz = Path(self.pasta.name)
        self.chave = self.raiz / "privado" / "chave.pem"
        self.chave.parent.mkdir()
        self.chave.write_text("x", encoding="utf-8")
        self.chave.chmod(0o600)
        self.arquivo = self.raiz / "privado" / "config.json"
        self.dados = {"app_id": 1234, "repositorio": "dono/repo", "chave": str(self.chave), "trabalho": str(self.raiz / "trabalho")}
        self.escrever()

    def tearDown(self):
        self.pasta.cleanup()

    def escrever(self):
        self.arquivo.write_text(json.dumps(self.dados), encoding="utf-8")

    def carregar(self):
        return carregar({"PORTEIRO_APP_CONFIG": str(self.arquivo)})

    def test_le_a_configuracao_e_deriva_as_pastas_e_a_url(self):
        config = self.carregar()
        self.assertEqual(config.app_id, "1234")
        self.assertEqual(config.porta, self.raiz / "trabalho" / "porta")
        self.assertEqual(config.url_do_git, "https://github.com/dono/repo.git")
        self.assertEqual(config.nome_do_repositorio, "repo")

    def test_o_padrao_fica_em_reservas_privadas(self):
        self.assertEqual(caminho_do_arquivo({}), Path("~/reservas-privadas/porteiro-app/config.json").expanduser())

    def test_chave_com_permissao_aberta_recusa(self):
        self.chave.chmod(0o640)
        with self.assertRaisesRegex(ErroDeConfiguracao, "chmod 600"):
            self.carregar()

    def test_chave_ausente_recusa(self):
        self.chave.unlink()
        with self.assertRaisesRegex(ErroDeConfiguracao, "não está em"):
            self.carregar()

    def test_chave_dentro_de_repositorio_git_recusa(self):
        subprocess.run(["git", "init", "-q", str(self.raiz / "privado")], check=True, capture_output=True)
        with self.assertRaisesRegex(ErroDeConfiguracao, "repositório git"):
            self.carregar()

    def test_chave_dentro_da_pasta_de_trabalho_recusa(self):
        trabalho = self.raiz / "trabalho"
        trabalho.mkdir()
        dentro = trabalho / "chave.pem"
        dentro.write_text("x", encoding="utf-8")
        dentro.chmod(0o600)
        self.dados["chave"] = str(dentro)
        self.escrever()
        with self.assertRaisesRegex(ErroDeConfiguracao, "pasta de trabalho"):
            self.carregar()

    def test_campo_faltando_recusa(self):
        del self.dados["app_id"]
        self.escrever()
        with self.assertRaisesRegex(ErroDeConfiguracao, "app_id"):
            self.carregar()

    def test_json_quebrado_recusa(self):
        self.arquivo.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ErroDeConfiguracao, "não consegui ler"):
            self.carregar()

    def test_repositorio_sem_dono_recusa(self):
        self.dados["repositorio"] = "repo"
        self.escrever()
        with self.assertRaisesRegex(ErroDeConfiguracao, "dono"):
            self.carregar()


if __name__ == "__main__":
    unittest.main()
