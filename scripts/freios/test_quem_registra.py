import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts.freios import quem_registra, registrar_na_pr, registro_estruturado
from scripts.freios.github_api import Postado
from scripts.freios.quem_registra import caminhos_do_dono, falta_do_postador, separar
from scripts.freios.registro_da_pr import Pr, completar_com_o_ci, conferir, ler
from scripts.freios.ci_de_teste import corridas_boas, rodadas_de_mentira, texto_de_mentira
from scripts.freios.test_ci_exigido import TESTE_LIDO
from scripts.freios.test_registro_da_pr import DONO, FECHA, REPO
from scripts.freios.test_registro_estruturado import ARQUIVOS, CONSERTO, HEAD, SAIDA, comentario
from scripts.freios.test_registro_reconferido import ALTA, respostas
from scripts.freios.test_registro_estruturado import registro

AQUILES = "aquilesneri"
KYPH = "Kyph3rzer0"
CASA = [DONO, "dependabot[bot]"]
CORPO = f"Atenção: MÉDIA\nCategoria: recurso\n\n{FECHA}\n"
SENSIVEL = [".github/workflows/freios.yml"]


def da_revisao(revisora=KYPH, autora=AQUILES, **mudancas):
    sessao = {"autora": autora, "revisora": revisora, "agente": "Claude Code", "transcricao_sha256": "0" * 64}
    return comentario(registro(regras=respostas(), sessao=sessao, **mudancas))


def contexto(arquivos=ARQUIVOS):
    return SimpleNamespace(arquivos=list(arquivos))


class Cliente:
    def __init__(self, postados, autor=AQUILES, arquivos=ARQUIVOS, quem=KYPH, corpo=CORPO):
        self.repositorio = REPO
        self.corpo = corpo
        self.autor, self.postados, self.arquivos, self.quem = autor, postados, arquivos, quem
        self.escritas = []

    def quem_sou(self):
        return self.quem

    def corridas_do_commit(self, sha):
        return corridas_boas(sha)

    def texto_do_arquivo(self, caminho, ref):
        return texto_de_mentira(caminho, ref)

    def rodadas_da_suite(self, suite):
        return rodadas_de_mentira(suite)

    def pedir(self, metodo, caminho, corpo=None):
        if metodo != "GET":
            self.escritas.append((caminho, corpo))
            return None
        if caminho.startswith("compare/"):
            return {"merge_base_commit": {"sha": SAIDA}}
        return {"body": self.corpo, "head": {"sha": HEAD}, "user": {"login": self.autor}, "base": {"ref": "main"}}

    def todas(self, caminho):
        if caminho.endswith("/comments"):
            return [
                {"body": corpo, "author_association": "COLLABORATOR", "created_at": f"2026-01-0{i}", "user": {"login": login}}
                for i, (login, corpo) in enumerate(self.postados, 1)
            ]
        if caminho.endswith("/commits"):
            return [{"sha": CONSERTO}, {"sha": HEAD}]
        return [{"filename": a} for a in self.arquivos] if caminho.endswith("/files") else []


class OPostadorDoRegistro(unittest.TestCase):
    def test_em_caminho_livre_qualquer_um_registra_inclusive_quem_abriu_a_pr(self):
        for login in (KYPH, AQUILES, ""):
            self.assertIsNone(falta_do_postador(login, contexto(), CASA))

    def test_em_caminho_do_dono_so_o_dono_registra(self):
        falta = falta_do_postador(KYPH, contexto(arquivos=SENSIVEL), CASA)
        self.assertIn("só o dono registra", falta)
        self.assertIn(SENSIVEL[0], falta)
        self.assertIsNone(falta_do_postador(DONO, contexto(arquivos=SENSIVEL), CASA))
        self.assertIn("só o dono", falta_do_postador(DONO.upper(), contexto(arquivos=SENSIVEL), CASA))
        self.assertIn("só o dono", falta_do_postador("", contexto(arquivos=SENSIVEL), CASA))

    def test_a_falta_cita_ate_tres_caminhos(self):
        arquivos = [f".github/{n}" for n in "abcd"]
        falta = falta_do_postador(KYPH, contexto(arquivos=arquivos), CASA)
        self.assertIn(".github/c", falta)
        self.assertNotIn(".github/d", falta)

    def test_os_caminhos_do_dono_vem_do_codeowners(self):
        dono = [
            ".github/x", ".githooks/pre-push", ".agents/skills/x/SKILL.md", "scripts/freios/a.py", "scripts/porteiro/a.py",
            "packaging/a.spec", "backend/requirements.txt", "AGENTS.md", "CLAUDE.md", "backend/browser_manager.py",
            "backend/aquecimento_mao.py", "pyproject.toml", "frontend/vite.config.ts", "backend/tests/conftest.py",
        ]
        livres = ["backend/main.py", "frontend/src/App.tsx", "docs/AGENTS.md", "README.md", "backend/requirements.txt.md"]
        self.assertEqual(caminhos_do_dono(dono + livres), dono)

    def test_o_padrao_que_so_tem_nome_casa_em_qualquer_pasta_e_o_com_barra_so_na_raiz(self):
        self.assertTrue(quem_registra.casa("conftest.py", "a/b/conftest.py"))
        self.assertFalse(quem_registra.casa("/conftest.py", "a/conftest.py"))
        self.assertTrue(quem_registra.casa("/AGENTS.md", "AGENTS.md"))
        self.assertFalse(quem_registra.casa("/backend/x/", "backend/y/a"))
        self.assertTrue(quem_registra.casa("/backend/x/", "backend/x/a"))
        self.assertFalse(quem_registra.casa("/x/", "backend/x/a"))
        self.assertFalse(quem_registra.casa("/.github/", "docs/.github/a.yml"))
        self.assertTrue(quem_registra.casa("/backend/aquecimento_*.py", "backend/aquecimento_aba.py"))
        self.assertFalse(quem_registra.casa("/backend/aquecimento_*.py", "backend/aquecimento_x/y.py"))


class OsPadroesDoDono(unittest.TestCase):
    def test_linha_de_comentario_nao_e_padrao(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as pasta:
            (Path(pasta) / ".github").mkdir()
            (Path(pasta) / ".github" / "CODEOWNERS").write_text("# so o dono\n\n/a/ @dono\n  # outro\n*.md @dono\n", encoding="utf-8")
            with mock.patch.object(quem_registra, "RAIZ_PADRAO", Path(pasta)):
                self.assertEqual(quem_registra.padroes_do_dono(), ["/a/", "*.md"])


class SepararOsRegistros(unittest.TestCase):
    def test_o_que_nao_vale_e_ignorado_com_o_motivo_e_o_que_vale_fica(self):
        bom, ruim = da_revisao(), da_revisao() + "\n"
        validos, descartados = separar([Postado(KYPH, ruim), Postado(DONO, bom)], contexto(arquivos=SENSIVEL), CASA)
        self.assertEqual(validos, [bom])
        self.assertEqual(len(descartados), 1)
        self.assertIn(f"de {KYPH} foi ignorado", descartados[0])
        self.assertIn("só o dono", descartados[0])

    def test_login_desconhecido_aparece_no_aviso(self):
        _, descartados = separar([Postado("", da_revisao())], contexto(arquivos=SENSIVEL), CASA)
        self.assertIn("quem não sei", descartados[0])

    def test_conversa_comum_fica_e_nao_gera_aviso(self):
        validos, descartados = separar([Postado(KYPH, "subi o conserto")], contexto(arquivos=SENSIVEL), CASA)
        self.assertEqual((validos, descartados), (["subi o conserto"], []))

    def test_veredito_que_reprova_de_quem_nao_pode_conceder_continua_reprovando(self):
        ruim = da_revisao(veredito="FINDINGS")
        validos, descartados = separar([Postado(KYPH, ruim)], contexto(arquivos=SENSIVEL), CASA)
        self.assertEqual((validos, descartados), ([ruim], []))

    def test_clean_misturado_com_findings_nao_concede(self):
        misto = da_revisao() + "\nVeredito: FINDINGS\n"
        self.assertEqual(separar([Postado(KYPH, misto)], contexto(arquivos=SENSIVEL), CASA)[1], [])
        self.assertFalse(quem_registra.pode_conceder(misto))
        self.assertFalse(quem_registra.pode_conceder("sem veredito"))
        self.assertTrue(quem_registra.pode_conceder(da_revisao()))


class ACheckEmPrDeColaborador(unittest.TestCase):
    def veredito(self, cliente):
        return conferir(completar_com_o_ci(cliente, ler(cliente, "7")))

    def test_o_proprio_autor_pode_postar_o_registro_em_caminho_livre(self):
        ok, mensagem = self.veredito(Cliente([(AQUILES, da_revisao())]))
        self.assertTrue(ok, mensagem)

    def test_o_aviso_some_quando_ha_um_registro_que_vale(self):
        cliente = Cliente(
            [(KYPH, da_revisao(atencao="ALTA")), (DONO, da_revisao(atencao="ALTA"))], arquivos=ARQUIVOS + SENSIVEL, corpo=ALTA
        )
        ok, mensagem = self.veredito(cliente)
        self.assertTrue(ok, mensagem)
        self.assertNotIn("ignorado", mensagem)

    def test_caminho_do_dono_so_passa_com_o_registro_do_dono(self):
        outro = Cliente([(KYPH, da_revisao())], arquivos=ARQUIVOS + SENSIVEL)
        ok, mensagem = self.veredito(outro)
        self.assertFalse(ok)
        self.assertIn("só o dono registra", mensagem)

    def test_o_dono_registra_em_caminho_do_dono_e_o_registro_estruturado_continua_reconferido(self):
        com_dono = Cliente([(DONO, da_revisao(atencao="ALTA"))], arquivos=ARQUIVOS + SENSIVEL)
        pr = ler(com_dono, "7")
        self.assertEqual(pr.descartados, [])
        self.assertEqual(len(pr.registros), 1)
        sem_mutante = Cliente([(DONO, da_revisao(atencao="ALTA", mutantes=[]))], arquivos=ARQUIVOS + SENSIVEL)
        ok, mensagem = self.veredito(sem_mutante)
        self.assertFalse(ok)
        self.assertIn("não tem nenhum mutante", mensagem)

    def test_pr_do_dono_nao_filtra_nem_le_os_commits(self):
        cliente = Cliente([("qualquer", da_revisao())], autor=DONO)
        pr = ler(cliente, "7")
        self.assertEqual((pr.registros, pr.descartados), ([da_revisao()], []))


def publicar(cliente, dados):
    saida = io.StringIO()
    with tempfile.TemporaryDirectory() as pasta, contextlib.redirect_stdout(saida):
        arquivo = Path(pasta) / "registro.json"
        arquivo.write_text(registro_estruturado.json.dumps(dados), encoding="utf-8")
        original = registrar_na_pr.Cliente
        registrar_na_pr.Cliente = lambda env: cliente
        try:
            codigo = registrar_na_pr.main(["revisao", "--pr", "7", "--registro", str(arquivo), "--publicar"], {"GITHUB_REPOSITORY": REPO})
        finally:
            registrar_na_pr.Cliente = original
    return codigo, saida.getvalue()


def dados_da_revisao(revisora=KYPH, **mudancas):
    sessao = {"autora": AQUILES, "revisora": revisora, "agente": "Claude Code", "transcricao_sha256": "0" * 64}
    return registro(regras=respostas(), sessao=sessao, **mudancas)


class OPublicadorRecusaOQueOCheckIgnoraria(unittest.TestCase):
    def test_o_outro_socio_publica(self):
        cliente = Cliente([])
        codigo, saida = publicar(cliente, dados_da_revisao())
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(len(cliente.escritas), 1)

    def test_o_autor_da_pr_publica_a_propria_revisao_em_caminho_livre(self):
        cliente = Cliente([], quem=AQUILES)
        codigo, saida = publicar(cliente, dados_da_revisao())
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(len(cliente.escritas), 1)

    def test_caminho_do_dono_so_o_dono_publica(self):
        cliente = Cliente([], arquivos=ARQUIVOS + SENSIVEL)
        codigo, saida = publicar(cliente, dados_da_revisao(atencao="ALTA"))
        self.assertEqual(codigo, 1, saida)
        self.assertIn("só o dono registra", saida)
        self.assertEqual(cliente.escritas, [])

    def test_o_dono_publica_em_caminho_do_dono(self):
        cliente = Cliente([], arquivos=ARQUIVOS + SENSIVEL, quem=DONO, corpo=ALTA)
        codigo, saida = publicar(cliente, dados_da_revisao(atencao="ALTA"))
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(len(cliente.escritas), 1)

    def test_pr_do_dono_nao_pergunta_quem_e_o_usuario(self):
        cliente = Cliente([], autor=DONO)
        cliente.quem_sou = None
        codigo, saida = publicar(cliente, dados_da_revisao())
        self.assertEqual(codigo, 0, saida)


if __name__ == "__main__":
    unittest.main()
