import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

AQUI = Path(__file__).resolve().parent
DORME = "import time; time.sleep(120)"


def carregar(raiz):
    os.environ["CB_VERIFICAR_RAIZ"] = str(raiz)
    especificacao = importlib.util.spec_from_file_location("verificar_sob_teste", AQUI / "verificar.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


class LimparSoMataOManagerDaCorrida(unittest.TestCase):
    def setUp(self):
        self.pasta_temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta_temporaria.cleanup)
        self.raiz = Path(self.pasta_temporaria.name)
        self.verificar = carregar(self.raiz)
        self.verificar.ESPERA_DO_SHUTDOWN = 1
        self.processos = []
        self.addCleanup(self.encerrar_processos)

    def encerrar_processos(self):
        for processo in self.processos:
            if processo.poll() is None:
                processo.kill()
            processo.wait()

    def iniciar(self, *argumentos):
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True}
        if argumentos:
            script = self.raiz / "falso" / "verificar.py"
            script.parent.mkdir(exist_ok=True)
            script.write_text(DORME + "\n")
            comando = [sys.executable, str(script), *argumentos]
        else:
            comando = [sys.executable, "-c", DORME]
        processo = subprocess.Popen(comando, stdin=subprocess.DEVNULL, **extra)
        self.processos.append(processo)
        time.sleep(0.5)
        return processo

    def corrida(self, nome, pid):
        pasta = self.raiz / nome
        (pasta / self.verificar.NOME_DOS_DADOS).mkdir(parents=True)
        (pasta / "instancia.json").write_text(json.dumps({"pid": pid, "porta": 1, "motor": "teste", "commit": "x", "inicio": 0}))
        return pasta

    def limpar(self, nome):
        self.pedidos = []
        self.mortes = []
        dados = str(self.raiz / nome / self.verificar.NOME_DOS_DADOS)

        def pedir(porta, metodo, caminho, *resto, **nomeados):
            self.pedidos.append((metodo, caminho))
            return 200, {"data_dir": dados}

        def matar(pids):
            self.mortes.extend(pids)
            self.matar_de_verdade(pids)

        self.matar_de_verdade = self.verificar.matar
        saida = io.StringIO()
        with mock.patch.object(self.verificar, "pedir", pedir), mock.patch.object(self.verificar, "matar", matar):
            with contextlib.redirect_stdout(saida):
                codigo = self.verificar.limpar(nome)
        return codigo, saida.getvalue()

    def servir_de(self, nome):
        return ["servir", "--dados", str(self.raiz / nome / self.verificar.NOME_DOS_DADOS)]

    def test_pid_reaproveitado_por_processo_de_fora_nao_e_morto(self):
        usuario = self.iniciar()
        self.corrida("pid-reusado", usuario.pid)
        codigo, saida = self.limpar("pid-reusado")
        self.assertIsNone(usuario.poll(), saida)
        self.assertIn("não é o Manager desta corrida", saida)
        self.assertNotIn(("POST", "/api/shutdown"), self.pedidos)
        self.assertNotIn(usuario.pid, self.mortes)
        self.assertEqual(codigo, 0, saida)

    def test_servir_de_outra_corrida_nao_e_morto(self):
        outro = self.iniciar(*self.servir_de("outra-corrida"))
        self.corrida("esta-corrida", outro.pid)
        _, saida = self.limpar("esta-corrida")
        self.assertIsNone(outro.poll(), saida)
        self.assertNotIn(outro.pid, self.mortes)

    def test_outro_comando_do_verificar_na_mesma_pasta_nao_recebe_shutdown(self):
        outro = self.iniciar("dirigir", "--dados", str(self.raiz / "mesma" / self.verificar.NOME_DOS_DADOS))
        self.corrida("mesma", outro.pid)
        _, saida = self.limpar("mesma")
        self.assertNotIn(("POST", "/api/shutdown"), self.pedidos, saida)

    def test_manager_da_corrida_que_nao_para_e_morto(self):
        manager = self.iniciar(*self.servir_de("a-corrida"))
        self.corrida("a-corrida", manager.pid)
        codigo, saida = self.limpar("a-corrida")
        self.assertIsNotNone(manager.poll(), saida)
        self.assertIn(("POST", "/api/shutdown"), self.pedidos)
        self.assertEqual(self.mortes[:1], [manager.pid])
        self.assertEqual(codigo, 0, saida)

    def test_sem_conseguir_ler_a_linha_de_comando_nao_mata_e_falha(self):
        usuario = self.iniciar()
        self.corrida("duvida", usuario.pid)
        with mock.patch.object(self.verificar, "linha_de_comando", return_value=None):
            codigo, saida = self.limpar("duvida")
        self.assertIsNone(usuario.poll(), saida)
        self.assertIn("não consegui ler", saida)
        self.assertNotIn(usuario.pid, self.mortes)
        self.assertEqual(codigo, 1, saida)


if __name__ == "__main__":
    unittest.main()
