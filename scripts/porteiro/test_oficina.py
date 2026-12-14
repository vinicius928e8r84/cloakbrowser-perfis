import os
import sys
import tempfile
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

from scripts.porteiro import oficina, sorteio


@dataclass(frozen=True)
class Item:
    nome: str


class Sorteio(unittest.TestCase):
    ITENS = [Item(f"m{i:02d}") for i in range(30)]

    def test_abaixo_do_teto_ficam_todos_em_ordem(self):
        self.assertEqual(sorteio.sortear(list(reversed(self.ITENS)), 30, "head"), self.ITENS)

    def test_respeita_o_teto_e_depende_so_da_semente(self):
        primeira = sorteio.sortear(self.ITENS, 7, "head")
        self.assertEqual(len(primeira), 7)
        self.assertEqual(primeira, sorted(primeira, key=lambda item: item.nome))
        self.assertEqual(sorteio.sortear(list(reversed(self.ITENS)), 7, "head"), primeira)
        self.assertNotEqual(sorteio.sortear(self.ITENS, 7, "outro head"), primeira)

    def test_nao_e_so_o_comeco_da_lista(self):
        self.assertNotEqual(sorteio.sortear(self.ITENS, 7, "head"), self.ITENS[:7])

    def test_aceita_outro_nome(self):
        self.assertEqual(len(sorteio.sortear(["a", "b", "c"], 2, "s", nome=str)), 2)


class Arvore(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        for caminho in ("a/x.py", "a/.git/config", "a/node_modules/m/i.js", "a/b/__pycache__/x.pyc", "a/b/y.py", "a/.pytest_cache/v"):
            (self.pasta / caminho).parent.mkdir(parents=True, exist_ok=True)
            (self.pasta / caminho).write_text(caminho, encoding="utf-8")

    def arquivos(self, raiz):
        return sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file())

    def test_a_copia_deixa_de_fora_o_git_e_o_que_e_gerado(self):
        copia = oficina.copiar(self.pasta / "a", self.pasta / "c")
        self.assertEqual(self.arquivos(copia), ["b/y.py", "x.py"])

    def test_sobrepor_escreve_cria_pasta_e_apaga(self):
        oficina.sobrepor(self.pasta / "a", {"x.py": b"novo", "nova/z.py": b"z", "b/y.py": None, "nao/existe.py": None})
        self.assertEqual((self.pasta / "a/x.py").read_bytes(), b"novo")
        self.assertEqual((self.pasta / "a/nova/z.py").read_bytes(), b"z")
        self.assertFalse((self.pasta / "a/b/y.py").exists())

    def test_cada_bancada_e_uma_copia_e_ninguem_divide_a_mesma_ao_mesmo_tempo(self):
        bancadas = oficina.Bancadas(self.pasta / "a", self.pasta / "bancadas", 3)
        bancadas.preparar()
        self.assertEqual(sorted(p.name for p in (self.pasta / "bancadas").iterdir()), ["bancada-1", "bancada-2", "bancada-3"])

        def usar(bancada, item):
            marca = bancada / "ocupada"
            ja_estava = marca.exists()
            marca.write_text("x", encoding="utf-8")
            time.sleep(0.02)
            marca.unlink()
            return item * 2, ja_estava, (bancada / "x.py").read_text(encoding="utf-8")

        respostas = bancadas.cada(usar, range(12))
        self.assertEqual([r[0] for r in respostas], [i * 2 for i in range(12)])
        self.assertEqual({r[1] for r in respostas}, {False})
        self.assertEqual({r[2] for r in respostas}, {"a/x.py"})
        self.assertEqual(len(list((self.pasta / "bancadas").iterdir())), 3)

    def test_bancada_volta_para_a_fila_mesmo_quando_a_funcao_quebra(self):
        bancadas = oficina.Bancadas(self.pasta / "a", self.pasta / "bancadas", 0)
        self.assertEqual(bancadas.quantas, 1)

        def quebra(bancada, item):
            raise ValueError(item)

        with self.assertRaises(ValueError):
            bancadas.cada(quebra, [1])
        self.assertEqual(bancadas.cada(lambda bancada, item: bancada.name, [1, 2]), ["bancada-1", "bancada-1"])


class Processos(unittest.TestCase):
    def test_o_ambiente_nao_leva_git_nem_o_que_e_do_arnes(self):
        sujo = {"GIT_DIR": "x", "PORTEIRO_RELATO": "y", "COVERAGE_FILE": "z", "CAMINHO": "fica"}
        with mock.patch.dict(os.environ, sujo, clear=True):
            self.assertEqual(oficina.ambiente({"NOVA": "1"}), {"CAMINHO": "fica", "PYTHONDONTWRITEBYTECODE": "1", "NOVA": "1"})

    def test_rodar_devolve_codigo_e_saida_juntando_o_erro(self):
        programa = "import sys, os; print('fora'); print('erro', file=sys.stderr); print(os.environ['EXTRA'], os.getcwd()); sys.exit(3)"
        with tempfile.TemporaryDirectory() as pasta:
            codigo, saida = oficina.rodar([sys.executable, "-c", programa], pasta, {"EXTRA": "veio"})
            self.assertEqual(codigo, 3)
            self.assertIn("fora", saida)
            self.assertIn("erro", saida)
            self.assertIn(f"veio {Path(pasta).resolve()}", saida)

    def test_tempo_esgotado_mata_o_processo_e_os_filhos(self):
        with tempfile.TemporaryDirectory() as pasta:
            marca = Path(pasta) / "filho-terminou"
            filho = f"import time; time.sleep(3); open({str(marca)!r}, 'w').close()"
            programa = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {filho!r}]); print('comecou', flush=True); time.sleep(60)"
            inicio = time.monotonic()
            codigo, saida = oficina.rodar([sys.executable, "-c", programa], pasta, limite=1)
            self.assertEqual(codigo, oficina.TEMPO_ESGOTADO)
            self.assertIn("comecou", saida)
            self.assertLess(time.monotonic() - inicio, 30)
            time.sleep(4)
            self.assertFalse(marca.exists())


if __name__ == "__main__":
    unittest.main()
