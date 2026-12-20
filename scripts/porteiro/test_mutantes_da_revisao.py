import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.freios.ci_de_teste import corridas_boas, rodadas_de_mentira, texto_de_mentira
from scripts.freios.registro_da_pr import Pr
from scripts.freios.test_registro_da_pr import DONO, REPO, revisao
from scripts.freios.test_registro_estruturado import ARQUIVOS, CONSERTO, HEAD, SAIDA, comentario
from scripts.freios.test_registro_reconferido import COLABORADOR, CORPO, completo
from scripts.porteiro import mutantes_da_revisao as mr
from scripts.porteiro import oficina
from scripts.porteiro.mutantes_da_revisao import CONFERIU, FALHOU, NAO_CONFERIU, NAO_RODOU, PASSOU, REPROVOU, Troca
from scripts.porteiro.test_backend import CONTA, TESTES

PRODUTO, TESTE = "backend/conta.py", "backend/tests/test_conta.py"
TELA, TESTE_DA_TELA = "frontend/src/lib/soma.ts", "frontend/src/lib/soma.test.ts"
ARVORE = {
    "backend/__init__.py": "", PRODUTO: CONTA, "backend/tests/__init__.py": "", TESTE: TESTES,
    TELA: "export const soma = (a: number, b: number) => a + b;\n", TESTE_DA_TELA: "it('soma dois', () => {});\n",
}


def troca(**mudancas):
    return {"arquivo": PRODUTO, "linha": 6, "de": "a > b", "para": "a < b", "teste": f"{TESTE}::test_maior", **mudancas}


def da_tela(**mudancas):
    return {"arquivo": TELA, "linha": 1, "de": "a + b", "para": "a - b", "teste": f"{TESTE_DA_TELA}::soma dois", **mudancas}


class ComArvore(unittest.TestCase):
    def setUp(self):
        self._pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self._pasta.cleanup)
        self.raiz = Path(self._pasta.name) / "pr"
        self.trabalho = Path(self._pasta.name) / "trabalho"
        for caminho, texto in ARVORE.items():
            alvo = self.raiz / caminho
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(texto, encoding="utf-8")

    def conferir(self, *mutantes, rodar=mr.rodar):
        return mr.conferir(self.raiz, {"mutantes": list(mutantes)}, 120, self.trabalho, rodar)[1]


class ATroca(unittest.TestCase):
    def trocado(self, fonte, **mudancas):
        return mr.trocado(fonte, mr.trocas_de({"mutantes": [troca(**mudancas)]})[0])

    def test_troca_so_a_primeira_ocorrencia_da_linha_pedida(self):
        fonte = "x = a > b\ny = a > b or a > b\n"
        self.assertEqual(self.trocado(fonte, linha=2), "x = a > b\ny = a < b or a > b\n")

    def test_guarda_o_fim_de_linha_do_arquivo(self):
        self.assertEqual(self.trocado("x = 1\r\nif a > b:\r\n", linha=2), "x = 1\r\nif a < b:\r\n")

    def test_linha_sem_o_trecho_ou_fora_do_arquivo_nao_tem_troca(self):
        for linha in (1, 3, 0):
            with self.subTest(linha=linha):
                self.assertIsNone(self.trocado("x = 1\nif a > b:\n", linha=linha))

    def test_troca_vazia_ou_igual_nao_e_troca(self):
        self.assertIsNone(self.trocado("if a > b:\n", linha=1, de=""))
        self.assertIsNone(self.trocado("if a > b:\n", linha=1, para="a > b"))

    def test_mutante_incompleto_nao_da_para_conferir(self):
        for ruim in ({"arquivo": PRODUTO}, troca(linha="seis"), "texto"):
            with self.subTest(ruim=ruim), self.assertRaises(mr.NaoDeuParaConferir):
                mr.trocas_de({"mutantes": [ruim]})

    def test_registro_sem_mutantes(self):
        self.assertEqual(mr.trocas_de({}), [])
        self.assertEqual(mr.trocas_de({"mutantes": None}), [])


class AntesDeRodar(ComArvore):
    def nunca(self, *_):
        raise AssertionError("não era para rodar teste nenhum")

    def test_arquivo_que_nao_e_produto_ou_nao_existe(self):
        for arquivo in (TESTE, "backend/outro.py", "README.md", "../fora.py", "scripts/freios/freios.py"):
            with self.subTest(arquivo=arquivo):
                faltas = self.conferir(troca(arquivo=arquivo), rodar=self.nunca)
                self.assertIn("não é um arquivo de produto deste head", faltas[0])

    def test_produto_fora_da_pasta_por_link_nao_vale(self):
        fora = Path(self._pasta.name) / "fora.py"
        fora.write_text(CONTA, encoding="utf-8")
        os.symlink(fora, self.raiz / "backend" / "ligado.py")
        faltas = self.conferir(troca(arquivo="backend/ligado.py"), rodar=self.nunca)
        self.assertIn("não é um arquivo de produto deste head", faltas[0])

    def test_teste_que_nao_e_arquivo_de_teste_da_mesma_parte(self):
        for teste in (PRODUTO, "backend/tests/test_falta.py::test_x", f"{TESTE_DA_TELA}::soma dois", "-p::x"):
            with self.subTest(teste=teste):
                faltas = self.conferir(troca(teste=teste), rodar=self.nunca)
                self.assertIn("não é um arquivo de teste da mesma parte neste head", faltas[0])
        self.assertIn("da mesma parte", self.conferir(da_tela(teste=TESTE), rodar=self.nunca)[0])

    def test_linha_sem_o_trecho(self):
        self.assertIn("a linha 5 não tem o trecho da troca", self.conferir(troca(linha=5), rodar=self.nunca)[0])

    def test_troca_que_quebra_a_sintaxe_do_python_nao_vale(self):
        faltas = self.conferir(troca(para="a >"), rodar=self.nunca)
        self.assertIn("deixa de ser Python válido", faltas[0])

    def test_uma_falta_antes_de_rodar_nao_roda_as_outras(self):
        self.assertEqual(len(self.conferir(troca(), troca(linha=5), rodar=self.nunca)), 1)

    def test_sem_mutante_nao_ha_o_que_rodar(self):
        self.assertEqual(self.conferir(rodar=self.nunca), [])
        self.assertFalse(self.trabalho.exists())


class NoBackendDeVerdade(ComArvore):
    def test_teste_que_mata_a_troca_vale_e_o_arquivo_da_pr_fica_como_estava(self):
        self.assertEqual(self.conferir(troca()), [])
        self.assertEqual((self.raiz / PRODUTO).read_text(encoding="utf-8"), CONTA)
        self.assertEqual((self.trabalho / "copia" / PRODUTO).read_text(encoding="utf-8"), CONTA)

    def test_teste_que_continua_passando_com_a_troca(self):
        faltas = self.conferir(troca(teste=f"{TESTE}::test_soma"))
        self.assertEqual(len(faltas), 1)
        self.assertIn("test_soma continua passando com a troca", faltas[0])

    def test_troca_que_o_teste_nao_ve(self):
        faltas = self.conferir(troca(de="a > b", para="a >= b"))
        self.assertIn("continua passando com a troca", faltas[0])

    def test_teste_que_ja_falha_sem_a_troca(self):
        (self.raiz / TESTE).write_text(TESTES + "\n\ndef test_ruim():\n    assert conta.soma(1, 1) == 3\n", encoding="utf-8")
        faltas = self.conferir(troca(teste=f"{TESTE}::test_ruim"))
        self.assertIn("não passa no código como está (falhou)", faltas[0])
        self.assertIn("assert", faltas[0])

    def test_caso_que_nao_existe(self):
        faltas = self.conferir(troca(teste=f"{TESTE}::test_que_nao_existe"))
        self.assertIn("não passa no código como está (não rodou)", faltas[0])

    def test_teste_pulado_nao_conta_como_passou(self):
        pulado = "\n".join([TESTES, "", "import pytest", "", "", "@pytest.mark.skip", "def test_pulado():", "    assert conta.maior(2, 1) == 2", ""])
        (self.raiz / TESTE).write_text(pulado, encoding="utf-8")
        faltas = self.conferir(troca(teste=f"{TESTE}::test_pulado"))
        self.assertIn("não passa no código como está (não rodou)", faltas[0])

    def test_troca_que_impede_a_importacao_nao_conta_como_morte(self):
        faltas = self.conferir(troca(linha=1, de="def soma", para="import nao_existe\ndef soma", teste=f"{TESTE}::test_soma"))
        self.assertIn("não chegou a rodar até o fim", faltas[0])

    def test_o_arquivo_de_teste_inteiro_tambem_serve(self):
        self.assertEqual(self.conferir(troca(teste=TESTE)), [])


class NaTela(ComArvore):
    def relato(self, *estados, sucesso=True):
        casos = [{"status": estado} for estado in estados]
        return {"success": sucesso, "testResults": [{"assertionResults": casos}]}

    def rodar_com(self, relato):
        pedidos = []

        def falso(comando, pasta, extras=None, limite=None):
            pedidos.append((comando, pasta, limite))
            saida = next(parte for parte in comando if str(parte).startswith("--outputFile=")).split("=", 1)[1]
            if relato is not None:
                Path(saida).write_text(json.dumps(relato), encoding="utf-8")
            return 0, "saída do vitest"

        with mock.patch.object(oficina, "rodar", falso):
            estado, _ = mr.rodar_na_tela(self.raiz, mr.trocas_de({"mutantes": [da_tela()]})[0], 77)
        return estado, pedidos

    def test_o_vitest_da_pr_roda_so_o_arquivo_e_o_caso_citados(self):
        _, pedidos = self.rodar_com(self.relato("passed"))
        comando, pasta, limite = pedidos[0]
        self.assertEqual(comando[:3], ["node", self.raiz / "frontend/node_modules/vitest/vitest.mjs", "run"])
        self.assertEqual(comando[-3:], ["src/lib/soma.test.ts", "-t", "soma\\ dois"])
        self.assertEqual((pasta, limite), (self.raiz / "frontend", 77))

    def test_estados_do_relato(self):
        casos = (
            (self.relato("passed", "skipped"), PASSOU), (self.relato("passed", "failed", sucesso=False), FALHOU),
            (self.relato("skipped"), NAO_RODOU), (self.relato(), NAO_RODOU), (self.relato("passed", sucesso=False), NAO_RODOU),
            (None, NAO_RODOU),
        )
        for relato, esperado in casos:
            with self.subTest(relato=relato):
                self.assertEqual(self.rodar_com(relato)[0], esperado)

    def test_sem_as_dependencias_da_tela_nao_da_para_conferir(self):
        with self.assertRaisesRegex(mr.NaoDeuParaConferir, "npm ci em frontend/"):
            self.conferir(da_tela())

    def test_a_copia_usa_os_modulos_da_pr_e_a_troca_e_desfeita(self):
        (self.raiz / "frontend/node_modules/vitest").mkdir(parents=True)
        vistos = []

        def rodar(copia, a_troca, limite):
            vistos.append((Path(copia) / TELA).read_text(encoding="utf-8"))
            self.assertTrue((Path(copia) / "frontend/node_modules/vitest").is_dir())
            return (PASSOU if len(vistos) == 1 else FALHOU), ""

        self.assertEqual(self.conferir(da_tela(), rodar=rodar), [])
        self.assertEqual(vistos, [ARVORE[TELA], ARVORE[TELA].replace("a + b", "a - b")])
        self.assertEqual((self.trabalho / "copia" / TELA).read_text(encoding="utf-8"), ARVORE[TELA])

    def test_o_teste_sem_a_troca_roda_uma_vez_por_teste_citado(self):
        (self.raiz / "frontend/node_modules/vitest").mkdir(parents=True)
        corridas = []

        def rodar(copia, a_troca, limite):
            corridas.append(a_troca.linha)
            return (PASSOU if len(corridas) == 1 else FALHOU), ""

        self.assertEqual(self.conferir(da_tela(), da_tela(de="a", para="b"), rodar=rodar), [])
        self.assertEqual(len(corridas), 3)


class ClienteFalso:
    def __init__(self, autor, registros):
        self.repositorio, self.autor, self.registros = REPO, autor, registros

    def corridas_do_commit(self, sha):
        return corridas_boas(sha)

    def rodadas_da_suite(self, suite):
        return rodadas_de_mentira(suite)

    def texto_do_arquivo(self, caminho, ref):
        return texto_de_mentira(caminho, ref)

    def pedir(self, metodo, caminho, corpo=None):
        if caminho.startswith("compare/"):
            return {"merge_base_commit": {"sha": SAIDA}}
        return {"body": CORPO, "head": {"sha": HEAD}, "user": {"login": self.autor}, "base": {"ref": "main"}}

    def todas(self, caminho):
        if caminho.endswith("/comments"):
            return [{"body": r, "author_association": "COLLABORATOR", "created_at": "2026"} for r in self.registros]
        if caminho.endswith("/commits"):
            return [{"sha": CONSERTO}, {"sha": HEAD}]
        return [{"filename": a} for a in ARQUIVOS] if caminho.endswith("/files") else []


class Baixar(unittest.TestCase):
    def baixar(self, autor, registros):
        saida = io.StringIO()
        with tempfile.TemporaryDirectory() as pasta, contextlib.redirect_stdout(saida):
            destino, github = Path(pasta) / "registro.json", Path(pasta) / "output"
            with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(github)}):
                codigo = mr.baixar(ClienteFalso(autor, registros), "7", destino)
            escrito = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else None
            ditas = github.read_text(encoding="utf-8").split() if github.exists() else []
        return codigo, escrito, ditas, saida.getvalue()

    def test_registro_aceito_pelo_check_e_gravado_com_as_partes_que_tem_mutante(self):
        codigo, escrito, ditas, _ = self.baixar(COLABORADOR, [comentario(completo())])
        self.assertEqual(codigo, CONFERIU)
        self.assertEqual(escrito, completo())
        self.assertEqual(ditas, ["tem=sim", "backend=sim", "tela=nao"])

    def test_vale_o_ultimo_registro_que_o_check_aceita(self):
        outro = completo(atencao="ALTA")
        codigo, escrito, _, _ = self.baixar(COLABORADOR, [comentario(completo()), comentario(outro), comentario(completo(base=HEAD))])
        self.assertEqual((codigo, escrito), (CONFERIU, outro))

    def test_colaborador_sem_registro_aceito_reprova(self):
        for registros in ([], [revisao(HEAD)], [comentario(completo(mutantes=[]))], [comentario(completo(head=CONSERTO))]):
            with self.subTest(registros=registros):
                codigo, escrito, ditas, saida = self.baixar(COLABORADOR, registros)
                self.assertEqual((codigo, escrito, ditas), (REPROVOU, None, ["tem=nao"]))
                self.assertIn("não tem, no head", saida)

    def test_pr_da_casa_nao_tem_o_que_reconferir(self):
        codigo, escrito, ditas, saida = self.baixar(DONO, [comentario(completo())])
        self.assertEqual((codigo, escrito, ditas), (CONFERIU, None, ["tem=nao"]))
        self.assertIn("é da casa", saida)


class Linha(ComArvore):
    def rodar(self, *argv):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = mr.main(list(argv), {"GITHUB_REPOSITORY": REPO})
        return codigo, saida.getvalue()

    def registro(self, dados):
        arquivo = Path(self._pasta.name) / "registro.json"
        arquivo.write_text(dados if isinstance(dados, str) else json.dumps(dados), encoding="utf-8")
        return str(arquivo)

    def test_conferir_passa_com_os_mutantes_mortos(self):
        codigo, saida = self.rodar("conferir", "--registro", self.registro({"mutantes": [troca()]}), "--pr", str(self.raiz))
        self.assertEqual(codigo, CONFERIU, saida)
        self.assertIn("1 reconferido(s)", saida)

    def test_conferir_reprova_e_diz_qual(self):
        vivo = troca(teste=f"{TESTE}::test_soma")
        codigo, saida = self.rodar("conferir", "--registro", self.registro({"mutantes": [troca(), vivo]}), "--pr", str(self.raiz))
        self.assertEqual(codigo, REPROVOU, saida)
        self.assertIn("1 de 2 não valem", saida)
        self.assertIn("test_soma continua passando", saida)

    def test_arquivo_que_nao_e_registro_ou_nao_existe(self):
        for arquivo in (self.registro("[1]"), self.registro("{quebrado"), str(self.raiz / "nao-existe.json")):
            with self.subTest(arquivo=arquivo):
                codigo, saida = self.rodar("conferir", "--registro", arquivo, "--pr", str(self.raiz))
                self.assertEqual(codigo, NAO_CONFERIU, saida)

    def test_baixar_pede_o_numero_da_pr(self):
        codigo, saida = self.rodar("baixar", "--registro", "x.json")
        self.assertEqual(codigo, NAO_CONFERIU)
        self.assertIn("uso:", saida)


if __name__ == "__main__":
    unittest.main()
