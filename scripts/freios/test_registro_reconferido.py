import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts.freios import registrar_na_pr, registro_estruturado
from scripts.freios.registro_da_pr import Pr, conferir, e_da_casa
from scripts.freios.ci_de_teste import ci_verde, corridas_boas, rodadas_de_mentira, texto_de_mentira
from scripts.freios.test_ci_exigido import TESTE_LIDO
from scripts.freios.test_registro_da_pr import DONO, FECHA, REPO, revisao
from scripts.freios.test_registro_estruturado import ARQUIVOS, CONSERTO, HEAD, PRODUTO, SAIDA, comentario, registro

COLABORADOR = "Kyph3rzer0"
CORPO = f"Atenção: MÉDIA\nCategoria: recurso\n\n{FECHA}\n"
ALTA = f"Atenção: ALTA\nCategoria: recurso\n\n{FECHA}\n\n## Prova real\n\nPROVADO 100% REAL\nHead: {HEAD}\n\n" + "Abri o app e criei um perfil. " * 3


def respostas():
    return [
        {"id": regra["id"], "resposta": "ok", "nota": f"conferido neste head, sem achado na regra {regra['id']}", **({"onde": PRODUTO} if regra["pede_onde"] else {})}
        for regra in registro_estruturado.carregar_regras()
    ]


def completo(**mudancas):
    return registro(regras=respostas(), **mudancas)


def pr(registros, **mudancas):
    base = {
        "corpo": CORPO, "head": HEAD, "registros": registros, "arquivos": list(ARQUIVOS), "autor": COLABORADOR,
        "repositorio": REPO, "base": SAIDA, "commits": [CONSERTO, HEAD],
        **ci_verde(), "testes_lidos": dict(TESTE_LIDO),
    }
    return Pr(**{**base, **mudancas})


class RegistroDaPrDeColaborador(unittest.TestCase):
    def test_quem_e_da_casa(self):
        self.assertTrue(e_da_casa(DONO))
        self.assertTrue(e_da_casa("dependabot[bot]"))
        for autor in (COLABORADOR, "aquilesneri", DONO.upper(), "", None):
            with self.subTest(autor=autor):
                self.assertFalse(e_da_casa(autor))

    def test_registro_so_de_texto_nao_vale_para_colaborador(self):
        ok, mensagem = conferir(pr([revisao(HEAD)]))
        self.assertFalse(ok, mensagem)
        self.assertIn("esta PR não é do dono", mensagem)
        self.assertIn("não traz o bloco estruturado", mensagem)
        self.assertIn(".agents/skills/revisar-pr", mensagem)

    def test_o_mesmo_registro_de_texto_vale_para_a_pr_do_dono(self):
        ok, mensagem = conferir(pr([revisao(HEAD)], autor=DONO))
        self.assertTrue(ok, mensagem)
        self.assertNotIn("reconferido", mensagem)

    def test_pr_sem_autor_conhecido_e_tratada_como_de_colaborador(self):
        ok, mensagem = conferir(pr([revisao(HEAD)], autor=None))
        self.assertFalse(ok, mensagem)
        self.assertIn("esta PR não é do dono", mensagem)

    def test_registro_estruturado_completo_passa(self):
        ok, mensagem = conferir(pr([comentario(completo())]))
        self.assertTrue(ok, mensagem)
        self.assertIn("revisão CLEAN com o registro estruturado reconferido", mensagem)

    def test_a_lista_de_regras_que_vale_e_a_da_main(self):
        ok, mensagem = conferir(pr([comentario(registro())]))
        self.assertFalse(ok, mensagem)
        self.assertIn("a regra R04 não foi respondida", mensagem)

    def test_sem_registro_no_head_a_falta_e_so_a_de_sempre(self):
        ok, mensagem = conferir(pr([]))
        self.assertFalse(ok, mensagem)
        self.assertIn("nenhum comentário ou revisão da PR é o registro", mensagem)
        self.assertNotIn("esta PR não é do dono", mensagem)

    def test_registro_de_outro_head_nao_e_reconferido(self):
        ok, mensagem = conferir(pr([comentario(completo(head=CONSERTO))]))
        self.assertFalse(ok, mensagem)
        self.assertNotIn("esta PR não é do dono", mensagem)

    def test_base_errada_no_registro(self):
        ok, mensagem = conferir(pr([comentario(completo(base=CONSERTO))]))
        self.assertFalse(ok, mensagem)
        self.assertIn(f"ponto em que a PR saiu da main ({SAIDA})", mensagem)

    def test_achado_resolvido_so_vale_em_commit_da_pr(self):
        achado = {"gravidade": "ALTA", "texto": "apaga o perfil", "resolvido_em": CONSERTO}
        self.assertTrue(conferir(pr([comentario(completo(achados=[achado]))]))[0])
        ok, mensagem = conferir(pr([comentario(completo(achados=[achado]))], commits=[HEAD]))
        self.assertFalse(ok, mensagem)
        self.assertIn("não é um commit desta PR", mensagem)

    def test_caminho_sensivel_pede_registro_com_atencao_alta(self):
        arquivos = [*ARQUIVOS, "backend/database.py"]
        mutantes = [{"arquivo": caminho, "linha": 3, "de": "<=", "para": "<", "teste": "backend/tests/test_conta.py"} for caminho in (PRODUTO, "backend/database.py")]
        lidos = {**TESTE_LIDO, "backend/database.py": texto_de_mentira("backend/database.py")}
        ok, mensagem = conferir(pr([comentario(completo(mutantes=mutantes))], arquivos=arquivos, corpo=ALTA, testes_lidos=lidos))
        self.assertFalse(ok, mensagem)
        self.assertIn("menor do que a que os caminhos da PR pedem (ALTA)", mensagem)
        ok, mensagem = conferir(pr([comentario(completo(mutantes=mutantes, atencao="ALTA"))], arquivos=arquivos, corpo=ALTA, testes_lidos=lidos))
        self.assertTrue(ok, mensagem)

    def test_o_maximo_de_sobreviventes_justificados_vem_dos_limites(self):
        justificado = {"mutante": "backend/conta.py:12 X #0", "porque": "o valor só muda o texto do log, nada lê"}
        self.assertTrue(conferir(pr([comentario(completo(sobreviventes_justificados=[justificado] * 3))]))[0])
        ok, mensagem = conferir(pr([comentario(completo(sobreviventes_justificados=[justificado] * 4))]))
        self.assertFalse(ok, mensagem)
        self.assertIn("o máximo é 3", mensagem)

    def test_arquivo_apagado_nao_pede_mutante(self):
        dados = completo(mutantes=[])
        ok, mensagem = conferir(pr([comentario(dados)], arquivos=[PRODUTO], apagados=[PRODUTO]))
        self.assertTrue(ok, mensagem)

    def test_um_registro_que_passa_basta_e_a_falta_dita_e_a_do_ultimo(self):
        ruim = comentario(completo(mutantes=[]))
        self.assertTrue(conferir(pr([ruim, comentario(completo())]))[0])
        self.assertTrue(conferir(pr([comentario(completo()), ruim]))[0])
        ok, mensagem = conferir(pr([comentario(completo(base=CONSERTO)), ruim]))
        self.assertFalse(ok, mensagem)
        self.assertIn("não tem nenhum mutante", mensagem)
        self.assertNotIn("ponto em que a PR saiu", mensagem)

    def test_texto_de_um_comentario_e_bloco_de_outro_nao_se_somam(self):
        so_do_texto = revisao(HEAD)
        bloco_de_quem_abriu = completo()
        bloco_de_quem_abriu["sessao"]["revisora"] = COLABORADOR
        so_o_bloco = comentario(bloco_de_quem_abriu)
        ok, mensagem = conferir(pr([so_o_bloco]))
        self.assertFalse(ok, mensagem)
        self.assertIn(f"o revisor do registro ({COLABORADOR}) é quem abriu a PR", mensagem)
        for registros in ([so_do_texto, so_o_bloco], [so_o_bloco, so_do_texto]):
            ok, mensagem = conferir(pr(registros))
            self.assertFalse(ok, mensagem)
            self.assertIn("comentários diferentes", mensagem)
            self.assertIn(f"o revisor do registro ({COLABORADOR}) é quem abriu a PR", mensagem)

    def test_texto_e_bloco_validos_em_comentarios_diferentes_passam_se_cada_comentario_tem_os_dois(self):
        ok, mensagem = conferir(pr([revisao(HEAD), comentario(completo())]))
        self.assertTrue(ok, mensagem)

    def test_veredito_que_reprova_continua_reprovando(self):
        ok, mensagem = conferir(pr([comentario(completo(veredito="FINDINGS")), comentario(completo())]))
        self.assertFalse(ok, mensagem)
        self.assertIn("tem o veredito FINDINGS", mensagem)


class ClienteFalso:
    def __init__(self, autor=COLABORADOR, registros=(), quem="sessao-b"):
        self.repositorio = REPO
        self.quem = quem
        self.autor = autor
        self.registros = list(registros)
        self.escritas = []
        self.lidas = []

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
            self.escritas.append((metodo, caminho, corpo))
            return None
        self.lidas.append(caminho)
        if caminho.startswith("compare/"):
            return {"merge_base_commit": {"sha": SAIDA}}
        return {"body": CORPO, "head": {"sha": HEAD}, "user": {"login": self.autor}, "base": {"ref": "main"}}

    def todas(self, caminho):
        self.lidas.append(caminho)
        if caminho.endswith("/comments"):
            return [
                {"body": r, "author_association": "COLLABORATOR", "created_at": "2026", "user": {"login": "sessao-b"}}
                for r in self.registros
            ]
        if caminho.endswith("/commits"):
            return [{"sha": CONSERTO}, {"sha": HEAD}]
        return [{"filename": a} for a in ARQUIVOS] if caminho.endswith("/files") else []


def rodar(cliente, dados, *argv):
    saida = io.StringIO()
    with tempfile.TemporaryDirectory() as pasta, contextlib.redirect_stdout(saida):
        arquivo = Path(pasta) / "registro.json"
        arquivo.write_text(dados if isinstance(dados, str) else json.dumps(dados), encoding="utf-8")
        original = registrar_na_pr.Cliente
        registrar_na_pr.Cliente = lambda env: cliente
        try:
            codigo = registrar_na_pr.main(["revisao", "--pr", "7", "--registro", str(arquivo), *argv], {"GITHUB_REPOSITORY": REPO})
        finally:
            registrar_na_pr.Cliente = original
    return codigo, saida.getvalue()


class PublicarORegistroDoDono(unittest.TestCase):
    def recusa(self, dados, *trechos):
        cliente = ClienteFalso(autor=DONO)
        codigo, saida = rodar(cliente, dados, "--publicar")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("Nada foi publicado na PR 7: o check não aceitaria este registro: ", saida)
        for trecho in trechos:
            self.assertIn(trecho, saida)
        self.assertEqual(cliente.escritas, [])

    def test_regra_que_falhou_com_veredito_clean(self):
        dados = completo()
        dados["regras"][3].update(resposta="falhou")
        self.recusa(dados, "o bloco estruturado do registro se contradiz", f"a regra {dados['regras'][3]['id']} não está respondida")

    def test_achado_media_aberto_com_veredito_clean(self):
        achado = {"gravidade": "MÉDIA", "texto": "apaga o perfil sem cópia"}
        self.recusa(completo(achados=[achado]), "o bloco estruturado do registro se contradiz", "é MÉDIA e está aberto")

    def test_autora_igual_a_revisora(self):
        dados = completo()
        dados["sessao"]["autora"] = dados["sessao"]["revisora"]
        self.recusa(dados, "o revisor do registro é o próprio autor")

    def test_sem_mutante_para_o_produto_alterado(self):
        self.recusa(completo(mutantes=[]), "o bloco estruturado do registro se contradiz", "não tem nenhum mutante")

    def test_registro_bom_do_dono_e_publicado_sem_ler_o_ponto_de_saida(self):
        cliente = ClienteFalso(autor=DONO)
        codigo, saida = rodar(cliente, completo(), "--publicar")
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(len(cliente.escritas), 1)
        self.assertFalse([lida for lida in cliente.lidas if lida.startswith("compare/")])

    def test_achado_resolvido_em_commit_do_registro_e_publicado(self):
        achado = {"gravidade": "ALTA", "texto": "apaga o perfil", "resolvido_em": CONSERTO}
        codigo, saida = rodar(ClienteFalso(autor=DONO), completo(achados=[achado]), "--publicar")
        self.assertEqual(codigo, 0, saida)

    def test_registro_de_texto_so_do_dono_continua_valendo(self):
        self.assertTrue(conferir(pr([revisao(HEAD)], autor=DONO))[0])


class PublicarORegistro(unittest.TestCase):
    def test_publica_o_bloco_e_o_check_passa(self):
        cliente = ClienteFalso()
        codigo, saida = rodar(cliente, completo(), "--publicar")
        self.assertEqual(codigo, 0, saida)
        metodo, caminho, corpo = cliente.escritas[0]
        self.assertEqual((metodo, caminho, corpo["event"], corpo["commit_id"]), ("POST", "pulls/7/reviews", "COMMENT", HEAD))
        self.assertEqual(registro_estruturado.extrair(corpo["body"]), completo())
        for linha in ("Veredito: CLEAN", f"Head: {HEAD}", "Autor: sessao-a", "Revisor: sessao-b", "Risco: MÉDIA"):
            self.assertIn(linha, corpo["body"])
        self.assertTrue(conferir(pr([corpo["body"]]))[0])
        self.assertIn("com o registro estruturado reconferido", saida)

    def test_o_ponto_de_saida_e_os_commits_sao_lidos_do_github(self):
        cliente = ClienteFalso()
        rodar(cliente, completo())
        self.assertIn(f"compare/main...{HEAD}", cliente.lidas)
        self.assertIn("pulls/7/commits", cliente.lidas)
        self.assertEqual(cliente.escritas, [])

    def test_pr_da_casa_nao_pede_o_ponto_de_saida(self):
        cliente = ClienteFalso(autor=DONO)
        codigo, saida = rodar(cliente, completo())
        self.assertEqual(codigo, 0, saida)
        self.assertFalse([lida for lida in cliente.lidas if lida.startswith("compare/")])

    def test_recusa_o_registro_que_o_check_nao_aceitaria(self):
        cliente = ClienteFalso()
        codigo, saida = rodar(cliente, completo(mutantes=[]), "--publicar")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("o check não aceitaria este registro", saida)
        self.assertIn("não tem nenhum mutante", saida)
        self.assertEqual(cliente.escritas, [])

    def test_registro_bom_ja_publicado_nao_libera_um_ruim(self):
        cliente = ClienteFalso(registros=[comentario(completo())])
        codigo, saida = rodar(cliente, completo(mutantes=[]), "--publicar")
        self.assertEqual(codigo, 1, saida)
        self.assertEqual(cliente.escritas, [])

    def test_findings_e_publicado_e_o_check_reprova(self):
        cliente = ClienteFalso()
        achado = {"gravidade": "ALTA", "texto": "apaga o perfil sem cópia"}
        codigo, saida = rodar(cliente, completo(veredito="FINDINGS", achados=[achado]), "--publicar")
        self.assertEqual(codigo, 1, saida)
        self.assertEqual(len(cliente.escritas), 1)
        self.assertIn("Veredito: FINDINGS", cliente.escritas[0][2]["body"])

    def test_head_do_registro_que_nao_e_o_da_pr(self):
        codigo, saida = rodar(ClienteFalso(), completo(head=CONSERTO), "--publicar")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("o head da PR agora é", saida)

    def test_registro_sem_os_campos_do_texto(self):
        dados = completo()
        dados["sessao"]["revisora"] = ""
        codigo, saida = rodar(ClienteFalso(), dados)
        self.assertEqual(codigo, 1, saida)
        self.assertIn("revisao pede --revisor", saida)

    def test_arquivo_que_nao_e_um_registro(self):
        for dados in ("[1, 2]", "{\"head\": 1}", "{quebrado"):
            with self.subTest(dados=dados):
                codigo, saida = rodar(ClienteFalso(), dados)
                self.assertEqual(codigo, 2, saida)

    def test_atencao_invalida_no_registro(self):
        codigo, saida = rodar(ClienteFalso(), completo(atencao="nenhuma"))
        self.assertEqual(codigo, 1, saida)
        self.assertIn("--risco é baixa, media ou alta", saida)


if __name__ == "__main__":
    unittest.main()
