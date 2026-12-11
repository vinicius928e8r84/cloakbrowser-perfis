import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from scripts.prova import lote_api_local as roteiro
from scripts.prova.lote_nota import ler_saida

RAIZ = Path(__file__).resolve().parents[2]
TEM_O_NECESSARIO = all(importlib.util.find_spec(nome) for nome in ("fastapi", "playwright"))


def restic_para_a_prova():
    por_variavel = os.environ.get("PROVA_RESTIC")
    achado = Path(por_variavel) if por_variavel else RAIZ / "build_restic" / "restic"
    return achado if achado.is_file() else None


def saida_de(funcao, *args, **kwargs):
    texto = io.StringIO()
    with contextlib.redirect_stdout(texto):
        retorno = funcao(*args, **kwargs)
    return retorno, texto.getvalue()


class ProcessoFalso:
    pid = 4242

    def __init__(self):
        self.parado = False

    def terminate(self):
        self.parado = True

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0 if self.parado else None


class Base(unittest.TestCase):
    def setUp(self):
        roteiro.conferir.falhou = False
        self.addCleanup(setattr, roteiro.conferir, "falhou", False)


class ConferirTest(Base):
    def test_escreve_ok_e_falhou_com_o_numero_da_pr(self):
        _, texto = saida_de(roteiro.conferir, 157, "a folha", True, "200")
        _, falha = saida_de(roteiro.conferir, 159, "o Host", False)
        self.assertEqual(texto, "OK     [#157] a folha 200\n")
        self.assertEqual(falha, "FALHOU [#159] o Host\n")

    def test_sem_numero_vale_para_a_parte_comum(self):
        _, texto = saida_de(roteiro.conferir, None, "o Manager subiu", True)
        self.assertEqual(texto, "OK     o Manager subiu\n")

    def test_ler_saida_separa_por_pr_e_a_parte_comum(self):
        texto = ""
        for pr, ok in ((None, True), (157, True), (159, False)):
            texto += saida_de(roteiro.conferir, pr, f"item {pr}", ok)[1]
        saida = ler_saida(texto + "RESULTADO: FALHOU\n")
        self.assertTrue(saida.terminou)
        self.assertEqual(saida.comum, [("OK", "item None")])
        self.assertEqual(saida.da_pr(157), [("OK", "item 157")])
        self.assertEqual(saida.da_pr(159), [("FALHOU", "item 159")])

    def test_uma_falha_liga_o_sinal_e_um_ok_nao_desliga(self):
        saida_de(roteiro.conferir, 157, "bom", True)
        self.assertFalse(roteiro.conferir.falhou)
        saida_de(roteiro.conferir, 157, "ruim", False)
        saida_de(roteiro.conferir, 157, "bom de novo", True)
        self.assertTrue(roteiro.conferir.falhou)


class NoLoteTest(unittest.TestCase):
    def test_le_lote_prs(self):
        with mock.patch.dict(os.environ, {"LOTE_PRS": "159"}):
            self.assertEqual(roteiro.no_lote(), ["159"])
        with mock.patch.dict(os.environ, {"LOTE_PRS": "157,159,200"}):
            self.assertEqual(roteiro.no_lote(), ["157", "159", "200"])

    def test_sem_a_variavel_usa_157_e_159(self):
        antes = {k: v for k, v in os.environ.items() if k != "LOTE_PRS"}
        with mock.patch.dict(os.environ, antes, clear=True):
            self.assertEqual(roteiro.no_lote(), ["157", "159"])


class RecusadoTest(unittest.TestCase):
    def test_so_vale_403_com_o_detail_do_middleware(self):
        self.assertTrue(roteiro.recusado((403, {"detail": roteiro.RECUSA})))
        self.assertEqual(roteiro.RECUSA, "Pedido de fora do Manager recusado")

    def test_outros_403_e_outros_status_nao_valem(self):
        self.assertFalse(roteiro.recusado((403, {"detail": "Senha errada"})))
        self.assertFalse(roteiro.recusado((403, {"detail": roteiro.RECUSA + "."})))
        self.assertFalse(roteiro.recusado((403, "texto")))
        self.assertFalse(roteiro.recusado((403, None)))
        self.assertFalse(roteiro.recusado((409, {"detail": roteiro.RECUSA})))
        self.assertFalse(roteiro.recusado((200, {"detail": roteiro.RECUSA})))


class ServidorFalso:
    def __init__(self, status=200, corpo=b"{}"):
        self.pedidos = []
        self.brutos = []
        pedidos, brutos = self.pedidos, self.brutos

        class Manipulador(BaseHTTPRequestHandler):
            def responder(self):
                tamanho = int(self.headers.get("Content-Length") or 0)
                pedidos.append(
                    {
                        "metodo": self.command,
                        "caminho": self.path,
                        "cabecalhos": {k.lower(): v for k, v in self.headers.items()},
                        "corpo": self.rfile.read(tamanho),
                    }
                )
                self.send_response(status)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = responder

            def log_message(self, *args):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Manipulador)
        self.porta = self.http.server_address[1]
        self.fio = threading.Thread(target=self.http.serve_forever, daemon=True)

    def __enter__(self):
        self.fio.start()
        return self

    def __exit__(self, *erro):
        self.http.shutdown()
        self.http.server_close()


class PedirTest(unittest.TestCase):
    def test_manda_host_do_manager_por_padrao_e_sem_origin(self):
        with ServidorFalso(corpo=b'{"ok": true}') as servidor:
            resposta = roteiro.pedir(servidor.porta, "GET", "/api/settings")
        pedido = servidor.pedidos[0]
        self.assertEqual(resposta, (200, {"ok": True}))
        self.assertEqual((pedido["metodo"], pedido["caminho"]), ("GET", "/api/settings"))
        self.assertEqual(pedido["cabecalhos"]["host"], f"127.0.0.1:{servidor.porta}")
        self.assertNotIn("origin", pedido["cabecalhos"])
        self.assertEqual(pedido["corpo"], b"")

    def test_manda_host_origin_e_corpo_json(self):
        with ServidorFalso(status=201, corpo=b'{"id": "a"}') as servidor:
            resposta = roteiro.pedir(
                servidor.porta,
                "POST",
                "/api/profiles",
                {"name": "Perfil"},
                host="rebind.example:1",
                origem="https://site.example",
            )
        pedido = servidor.pedidos[0]
        self.assertEqual(resposta, (201, {"id": "a"}))
        self.assertEqual(pedido["cabecalhos"]["host"], "rebind.example:1")
        self.assertEqual(pedido["cabecalhos"]["origin"], "https://site.example")
        self.assertEqual(pedido["cabecalhos"]["content-type"], "application/json")
        self.assertEqual(json.loads(pedido["corpo"]), {"name": "Perfil"})

    def test_corpo_que_nao_e_json_volta_como_texto(self):
        with ServidorFalso(status=403, corpo=b"<html>fora</html>") as servidor:
            resposta = roteiro.pedir(servidor.porta, "GET", "/")
        self.assertEqual(resposta, (403, "<html>fora</html>"))


class UpgradeTest(unittest.TestCase):
    def test_pede_o_upgrade_de_websocket_com_o_host_dado_e_devolve_a_linha_de_status(self):
        with ServidorFalso(status=403) as servidor:
            linha = roteiro.upgrade(servidor.porta, "rebind.example:9")
        pedido = servidor.pedidos[0]
        self.assertEqual(linha, "HTTP/1.0 403 Forbidden")
        self.assertEqual(pedido["caminho"], "/api/profiles/x/cdp")
        self.assertEqual(pedido["cabecalhos"]["host"], "rebind.example:9")
        self.assertEqual(pedido["cabecalhos"]["upgrade"], "websocket")
        self.assertEqual(pedido["cabecalhos"]["sec-websocket-version"], "13")


class ProvaTest(Base):
    def setUp(self):
        super().setUp()
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.rodadas = 0
        self.processo = ProcessoFalso()
        self.chamadas = []
        self.status = {"runtime_mode": "native"}
        self.quebra = None

    def trecho(self, nome, retorno=None):
        def feito(*args, **kwargs):
            self.chamadas.append(nome)
            if self.quebra == nome:
                raise RuntimeError(f"o trecho {nome} quebrou")
            return retorno

        return feito

    def rodar(self, prs):
        self.rodadas += 1
        self.base = Path(self.pasta.name) / f"base{self.rodadas}"

        def navegador(porta, no_lote, senha):
            self.chamadas.append("navegador")
            self.senha_do_navegador = senha
            if self.quebra == "navegador":
                raise RuntimeError("o navegador quebrou")

        def pedir(porta, metodo, caminho, *args, **kwargs):
            if self.quebra == "status":
                raise RuntimeError("o status quebrou")
            return 200, self.status

        com = mock.patch.multiple(
            roteiro,
            subir=lambda arvore, base, porta: self.processo,
            pedir=pedir,
            porta_livre=lambda: 5555,
            trecho_159_api=self.trecho("159"),
            trecho_157=self.trecho("157", "a-senha"),
            juntas_api=self.trecho("juntas"),
            navegador=navegador,
        )
        with mock.patch.dict(os.environ, {"LOTE_PRS": prs}), com:
            try:
                return saida_de(roteiro.prova, RAIZ, self.base)
            except RuntimeError as erro:
                return erro, ""

    def test_roda_so_os_trechos_das_prs_do_lote(self):
        codigo, texto = self.rodar("157")
        self.assertEqual(self.chamadas, ["157", "navegador"])
        self.assertEqual(codigo, 0)
        self.assertNotIn("FORA   [#159]", texto)

    def test_so_a_159_no_lote(self):
        codigo, texto = self.rodar("159")
        self.assertEqual(self.chamadas, ["159", "navegador"])
        self.assertEqual(self.senha_do_navegador, "senha-que-nao-existe")
        self.assertEqual(codigo, 0)
        self.assertIn("FORA   [#159] Mac: a janela do app", texto)

    def test_o_trecho_das_duas_juntas_so_entra_com_as_duas_no_lote(self):
        self.rodar("157")
        self.assertNotIn("juntas", self.chamadas)
        self.chamadas.clear()
        self.rodar("159")
        self.assertNotIn("juntas", self.chamadas)
        self.chamadas.clear()
        self.rodar("157,159")
        self.assertEqual(self.chamadas, ["159", "157", "juntas", "navegador"])
        self.assertEqual(self.senha_do_navegador, "a-senha")

    def test_a_linha_fora_da_159_so_sai_com_a_159_no_lote(self):
        _, sem = self.rodar("157")
        _, com = self.rodar("157,159")
        self.assertEqual(ler_saida(sem).da_pr(159), [])
        self.assertEqual([m for m, _ in ler_saida(com).da_pr(159)], ["FORA"])

    def test_termina_com_resultado_tudo_certo_e_devolve_0(self):
        codigo, texto = self.rodar("157,159")
        self.assertEqual(codigo, 0)
        self.assertTrue(texto.endswith("RESULTADO: tudo certo\n"))
        saida = ler_saida(texto)
        self.assertTrue(saida.terminou)
        self.assertEqual([m for m, _ in saida.comum], ["OK", "OK"])
        self.assertTrue(self.processo.parado)
        self.assertEqual((self.base / "pid.txt").read_text(), "4242")

    def test_uma_conferencia_que_falha_da_resultado_falhou_e_1(self):
        def com_falha(nome, retorno=None):
            def feito(*args, **kwargs):
                roteiro.conferir(159, "o Host de fora", False)

            return feito

        with mock.patch.object(self, "trecho", com_falha):
            codigo, texto = self.rodar("159")
        self.assertEqual(codigo, 1)
        self.assertTrue(texto.rstrip().endswith("RESULTADO: FALHOU"))
        self.assertEqual(ler_saida(texto).da_pr(159)[0][0], "FALHOU")

    def test_o_manager_de_teste_para_mesmo_quando_um_trecho_quebra(self):
        for nome in ("159", "157", "juntas", "navegador"):
            with self.subTest(nome):
                self.processo = ProcessoFalso()
                self.quebra = nome
                erro, texto = self.rodar("157,159")
                self.assertIsInstance(erro, RuntimeError)
                self.assertTrue(self.processo.parado)
                self.assertFalse(ler_saida(texto).terminou)
                self.assertNotIn("RESULTADO:", texto)

    def test_o_manager_para_tambem_quando_a_leitura_do_status_quebra(self):
        self.quebra = "status"
        erro, texto = self.rodar("157,159")
        self.assertIsInstance(erro, RuntimeError)
        self.assertTrue(self.processo.parado)
        self.assertNotIn("RESULTADO:", texto)

    def test_runtime_que_nao_e_o_nativo_falha_na_parte_comum(self):
        self.status = {"runtime_mode": "docker"}
        codigo, texto = self.rodar("157,159")
        saida = ler_saida(texto)
        self.assertEqual(codigo, 1)
        self.assertEqual(saida.comum[0][0], "FALHOU")
        self.assertIn("runtime nativo", saida.comum[0][1])
        self.assertTrue(texto.rstrip().endswith("RESULTADO: FALHOU"))


@unittest.skipUnless(TEM_O_NECESSARIO, "faltam fastapi e playwright (pip install -r backend/requirements.txt)")
@unittest.skipUnless(restic_para_a_prova(), "falta o restic (python -m scripts.baixar_restic build_restic ou PROVA_RESTIC)")
class PontaAPontaTest(unittest.TestCase):
    def test_o_roteiro_passa_na_arvore_atual_que_ja_tem_a_157_e_a_159(self):
        with tempfile.TemporaryDirectory() as pasta:
            base = Path(pasta) / "base"
            feito = subprocess.run(
                [sys.executable, str(Path(roteiro.__file__)), str(RAIZ), str(base)],
                capture_output=True,
                text=True,
                timeout=600,
                env={**os.environ, "LOTE_PRS": "157,159", "PROVA_RESTIC": str(restic_para_a_prova())},
            )
        saida = ler_saida(feito.stdout)
        self.assertEqual(feito.returncode, 0, feito.stdout + feito.stderr)
        self.assertTrue(saida.terminou)
        self.assertIn("RESULTADO: tudo certo", feito.stdout)
        for pr in (157, 159):
            marcas = [m for m, _ in saida.da_pr(pr)]
            self.assertIn("OK", marcas)
            self.assertNotIn("FALHOU", marcas)


if __name__ == "__main__":
    unittest.main()
