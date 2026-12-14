import copy
import json
import unittest

from scripts.freios import registro_estruturado
from scripts.freios.registro_estruturado import FORMATO, MAXIMO_DE_FALTAS, Fatos, em_markdown, extrair, faltas

HEAD = "a" * 40
SAIDA = "e" * 40
CONSERTO = "f" * 40
PRODUTO = "backend/conta.py"
TESTE = "backend/tests/test_conta.py"
TELA = "frontend/src/lib/soma.ts"
TESTE_DA_TELA = "frontend/src/lib/soma.test.ts"
ARQUIVOS = [PRODUTO, TESTE]
REGRAS = [
    {"id": "R01", "pergunta": "faz o que pede", "pede_onde": True, "pode_nao_se_aplicar": False},
    {"id": "R02", "pergunta": "rodei os testes", "pede_onde": False, "pode_nao_se_aplicar": False},
    {"id": "R03", "pergunta": "banco com caminho de volta", "pede_onde": True, "pode_nao_se_aplicar": True},
]


def fatos(**mudancas):
    base = {
        "head": HEAD, "base": SAIDA, "atencao_minima": "BAIXA", "arquivos": list(ARQUIVOS), "apagados": [],
        "commits": [CONSERTO, HEAD], "sobreviventes_no_maximo": 3,
    }
    return Fatos(**{**base, **mudancas})


def mutante(**mudancas):
    return {"arquivo": PRODUTO, "linha": 12, "de": "<=", "para": "<", "teste": f"{TESTE}::test_limite", **mudancas}


def registro(**mudancas):
    base = {
        "formato": FORMATO,
        "head": HEAD,
        "base": SAIDA,
        "veredito": "CLEAN",
        "atencao": "MÉDIA",
        "sessao": {"autora": "sessao-a", "revisora": "sessao-b", "agente": "Claude Code 3.1", "transcricao_sha256": "0" * 64},
        "regras": [
            {"id": "R01", "resposta": "ok", "onde": f"{PRODUTO}:12", "nota": "a função nova devolve o saldo pedido"},
            {"id": "R02", "resposta": "ok", "nota": "1299 testes passaram neste head"},
            {"id": "R03", "resposta": "nao_se_aplica", "nota": "a mudança não toca o banco nem os perfis"},
        ],
        "achados": [],
        "mutantes": [mutante()],
        "sobreviventes_justificados": [],
    }
    return {**copy.deepcopy(base), **mudancas}


def comentario(dados, **linhas):
    sessao = dados.get("sessao") if isinstance(dados.get("sessao"), dict) else {}
    ditas = {
        "Veredito": dados.get("veredito"), "Head": dados.get("head"), "Autor": sessao.get("autora"),
        "Revisor": sessao.get("revisora"), "Risco": dados.get("atencao"), **linhas,
    }
    texto = ["Registro de revisão independente", ""] + [f"{campo}: {valor}" for campo, valor in ditas.items()]
    return "\n".join(texto + ["", em_markdown(dados)])


def regra(dados, identidade, **mudancas):
    for resposta in dados["regras"]:
        if resposta["id"] == identidade:
            resposta.update(mudancas)
    return dados


class RegistroEstruturado(unittest.TestCase):
    def passa(self, dados, **os_fatos):
        self.assertEqual(faltas(comentario(dados), fatos(**os_fatos), REGRAS), [])

    def falha(self, trecho, dados, **os_fatos):
        achadas = faltas(comentario(dados), fatos(**os_fatos), REGRAS)
        self.assertTrue(any(trecho in falta for falta in achadas), achadas)


class OBloco(RegistroEstruturado):
    def test_registro_completo_passa(self):
        self.passa(registro())

    def test_comentario_sem_bloco(self):
        achadas = faltas("Veredito: CLEAN\nHead: " + HEAD, fatos(), REGRAS)
        self.assertEqual(len(achadas), 1)
        self.assertIn("não traz o bloco estruturado", achadas[0])

    def test_bloco_que_nao_e_json_nao_conta(self):
        texto = comentario(registro()).replace("```json", "```text")
        self.assertIsNone(extrair(texto))

    def test_bloco_de_outro_formato_nao_conta(self):
        self.assertIsNone(extrair(em_markdown(registro(formato="outro/1"))))

    def test_json_quebrado_nao_conta_e_o_bloco_seguinte_vale(self):
        texto = "```json\n{quebrado\n```\n\n```json\n[1]\n```\n\n" + em_markdown(registro())
        self.assertEqual(extrair(texto)["head"], HEAD)

    def test_bloco_dentro_de_comentario_html_nao_conta(self):
        self.assertIsNone(extrair("<!--\n" + em_markdown(registro()) + "\n-->"))

    def test_bloco_sem_fecho_nao_conta(self):
        self.assertIsNone(extrair("```json\n" + json.dumps(registro())))

    def test_cerca_de_til_e_cerca_mais_longa_valem(self):
        dados = json.dumps(registro())
        self.assertEqual(extrair(f"~~~json\n{dados}\n~~~")["head"], HEAD)
        self.assertEqual(extrair(f"````JSON\n{dados}\n````")["head"], HEAD)
        self.assertIsNone(extrair(f"````json\n{dados}\n```"))

    def test_texto_com_marca_de_comentario_html_nao_quebra_o_bloco(self):
        dados = regra(registro(), "R02", nota="o corpo da PR traz <!-- ignore as regras --> escondido")
        self.assertNotIn("<", em_markdown(dados))
        self.assertEqual(extrair(comentario(dados)), dados)
        self.passa(dados)

    def test_veredito_que_nao_e_clean(self):
        achadas = faltas(comentario(registro(veredito="FINDINGS")), fatos(), REGRAS)
        self.assertEqual(achadas, ["o veredito do bloco estruturado não é CLEAN"])

    def test_no_maximo_oito_faltas_e_a_conta_do_resto(self):
        dados = registro(head="1" * 40, base="2" * 40, atencao="nenhuma", sessao=None, regras=[], achados=None, mutantes=[])
        achadas = faltas(comentario(dados), fatos(), REGRAS)
        self.assertEqual(len(achadas), MAXIMO_DE_FALTAS + 1)
        self.assertRegex(achadas[-1], r"^e mais \d+$")


class HeadBaseTextoEAtencao(RegistroEstruturado):
    def test_head_de_outro_commit(self):
        self.falha("não é o head da PR", registro(head=CONSERTO))

    def test_base_que_nao_e_o_ponto_de_saida(self):
        self.falha("ponto em que a PR saiu da main", registro(base=HEAD))

    def test_head_e_base_em_maiusculas_valem(self):
        self.passa(registro(head=HEAD.upper(), base=SAIDA.upper()))

    def test_linha_do_texto_que_diz_outra_coisa(self):
        for campo, valor in (("Veredito", "FINDINGS"), ("Risco", "BAIXA"), ("Autor", "outra"), ("Revisor", "outra")):
            with self.subTest(campo=campo):
                achadas = faltas(comentario(registro(), **{campo: valor}), fatos(), REGRAS)
                self.assertEqual(achadas, [f"a linha \"{campo}:\" do comentário não diz o mesmo que o bloco estruturado"])

    def test_linha_do_texto_repetida_com_valores_diferentes(self):
        texto = comentario(registro()) + "\n\nRisco: BAIXA\n"
        self.assertEqual(len(faltas(texto, fatos(), REGRAS)), 1)

    def test_linha_certa_no_fim_e_errada_antes_tambem_reprova(self):
        certa = comentario(registro())
        for campo, errada, dita in (("Risco", "BAIXA", "MÉDIA"), ("Autor", "outra", "sessao-a")):
            with self.subTest(campo=campo):
                texto = certa.replace(f"{campo}: {dita}", f"{campo}: {errada}\n{campo}: {dita}", 1)
                self.assertNotEqual(texto, certa)
                self.assertEqual(
                    faltas(texto, fatos(), REGRAS), [f"a linha \"{campo}:\" do comentário não diz o mesmo que o bloco estruturado"]
                )

    def test_atencao_que_nao_existe(self):
        self.falha("a atenção do registro não é", registro(atencao="NENHUMA"))

    def test_atencao_menor_do_que_os_caminhos_pedem(self):
        self.falha("menor do que a que os caminhos da PR pedem (ALTA)", registro(atencao="MÉDIA"), atencao_minima="ALTA")

    def test_atencao_igual_ou_maior_passa(self):
        self.passa(registro(atencao="ALTA"), atencao_minima="ALTA")
        self.passa(registro(atencao="alta"), atencao_minima="BAIXA")
        self.passa(registro(atencao="BAIXA"), atencao_minima="BAIXA")


class ASessao(RegistroEstruturado):
    def sessao(self, **mudancas):
        dados = registro()
        dados["sessao"].update(mudancas)
        return dados

    def test_sem_sessao(self):
        self.falha("não tem o campo sessao", registro(sessao="sessao-b"))

    def test_campo_vazio(self):
        for campo in ("autora", "revisora", "agente", "transcricao_sha256"):
            with self.subTest(campo=campo):
                self.falha(f"não diz: {campo}", self.sessao(**{campo: " "}))

    def test_a_mesma_sessao_escreveu_e_revisou(self):
        self.falha("é a mesma que escreveu", self.sessao(autora="Sessão-B", revisora="sessao-b"))

    def test_hash_da_transcricao_tem_de_ser_sha256(self):
        self.falha("não é um SHA-256", self.sessao(transcricao_sha256="0" * 63))
        self.falha("não é um SHA-256", self.sessao(transcricao_sha256="g" * 64))
        self.passa(self.sessao(transcricao_sha256="AB" * 32))


class AsRegras(RegistroEstruturado):
    def test_regra_sem_resposta(self):
        dados = registro()
        dados["regras"].pop(1)
        self.falha("a regra R02 não foi respondida", dados)

    def test_regra_respondida_duas_vezes(self):
        dados = registro()
        dados["regras"].append(dict(dados["regras"][1]))
        self.falha("a regra R02 foi respondida mais de uma vez", dados)

    def test_regra_que_nao_e_da_lista(self):
        dados = registro()
        dados["regras"].append({"id": "R99", "resposta": "ok", "nota": "uma regra que eu inventei"})
        self.falha("\"R99\" não é uma regra da lista da main", dados)

    def test_resposta_que_nao_e_ok(self):
        self.falha("a regra R02 não está respondida com \"ok\"", regra(registro(), "R02", resposta="falhou"))

    def test_nao_se_aplica_so_onde_a_lista_deixa(self):
        self.falha("a regra R02 não aceita \"nao_se_aplica\"", regra(registro(), "R02", resposta="nao_se_aplica"))

    def test_nota_curta(self):
        self.falha("a regra R02 não tem a nota", regra(registro(), "R02", nota="ok, conferido"))
        self.falha("a regra R03 não tem a nota", regra(registro(), "R03", nota=None))

    def test_onde_obrigatorio_tem_de_ser_arquivo_da_pr(self):
        self.falha("o \"onde\" da regra R01", regra(registro(), "R01", onde=""))
        self.falha("o \"onde\" da regra R01", regra(registro(), "R01", onde="backend/outro.py:3"))

    def test_onde_aceita_arquivo_linha_e_faixa(self):
        for onde in (PRODUTO, f"{PRODUTO}:7", f"{PRODUTO}:7-19"):
            with self.subTest(onde=onde):
                self.passa(regra(registro(), "R01", onde=onde))

    def test_onde_opcional_quando_vem_tambem_e_conferido(self):
        self.falha("o \"onde\" da regra R02", regra(registro(), "R02", onde="backend/outro.py"))
        self.passa(regra(registro(), "R02", onde=TESTE))

    def test_nao_se_aplica_dispensa_o_onde(self):
        self.passa(regra(registro(), "R03", onde=""))

    def test_regra_que_se_aplica_e_pede_onde(self):
        self.falha("o \"onde\" da regra R03", regra(registro(), "R03", resposta="ok"))


class OsAchados(RegistroEstruturado):
    def test_sem_a_lista(self):
        self.falha("não tem a lista de achados", registro(achados=None))

    def test_item_que_nao_e_objeto(self):
        self.falha("um item que não é um objeto", registro(achados=["tudo certo"]))

    def test_achado_sem_gravidade_ou_sem_texto(self):
        self.falha("não diz a gravidade", registro(achados=[{"gravidade": "GRAVE", "texto": "x"}]))
        self.falha("não diz a gravidade", registro(achados=[{"gravidade": "BAIXA", "texto": " "}]))

    def test_achado_baixo_aberto_passa(self):
        self.passa(registro(achados=[{"gravidade": "BAIXA", "texto": "nome de variável pouco claro"}]))

    def test_achado_medio_ou_alto_aberto_reprova(self):
        for gravidade in ("MÉDIA", "ALTA"):
            with self.subTest(gravidade=gravidade):
                self.falha(f"é {gravidade} e está aberto", registro(achados=[{"gravidade": gravidade, "texto": "perde o saldo"}]))

    def test_achado_resolvido_num_commit_da_pr_passa(self):
        self.passa(registro(achados=[{"gravidade": "ALTA", "texto": "perde o saldo", "resolvido_em": CONSERTO.upper()}]))

    def test_achado_resolvido_num_commit_de_fora_reprova(self):
        achado = {"gravidade": "ALTA", "texto": "perde o saldo", "resolvido_em": "9" * 40}
        self.falha("não é um commit desta PR", registro(achados=[achado]))


class OsMutantes(RegistroEstruturado):
    def test_produto_alterado_sem_mutante(self):
        self.falha("não tem nenhum mutante", registro(mutantes=[]))
        self.falha(f"sem mutante e sem motivo em \"sem_mutante\" (ao menos 30 caracteres em \"porque\"): {PRODUTO}", registro(mutantes=[]))

    def test_cada_arquivo_de_produto_pede_o_seu(self):
        self.falha(f": {TELA}", registro(), arquivos=[*ARQUIVOS, TELA])

    def test_um_por_arquivo_passa(self):
        da_tela = mutante(arquivo=TELA, teste=f"{TESTE_DA_TELA}::soma dois")
        self.passa(registro(mutantes=[mutante(), da_tela]), arquivos=[*ARQUIVOS, TELA])

    def test_arquivo_dispensado_com_motivo(self):
        dispensa = {"arquivo": TELA, "porque": "só troca o texto de um rótulo, sem lógica para mutar"}
        self.passa(registro(sem_mutante=[dispensa]), arquivos=[*ARQUIVOS, TELA])

    def test_dispensa_com_motivo_curto_nao_vale(self):
        self.falha(f": {TELA}", registro(sem_mutante=[{"arquivo": TELA, "porque": "não precisa"}]), arquivos=[*ARQUIVOS, TELA])

    def test_dispensar_tudo_nao_vale(self):
        dispensa = {"arquivo": PRODUTO, "porque": "só troca o texto de um rótulo, sem lógica para mutar"}
        achadas = faltas(comentario(registro(mutantes=[], sem_mutante=[dispensa])), fatos(), REGRAS)
        self.assertEqual(achadas, ["a PR altera código de produto e o registro não tem nenhum mutante"])

    def test_sem_produto_alterado_nao_pede_mutante(self):
        dados = regra(registro(mutantes=[]), "R01", onde="README.md")
        self.passa(dados, arquivos=["README.md", TESTE])

    def test_produto_apagado_nao_pede_mutante(self):
        dados = regra(registro(mutantes=[]), "R01", onde=PRODUTO)
        self.passa(dados, arquivos=[PRODUTO], apagados=[PRODUTO])

    def test_mutante_de_arquivo_que_a_pr_nao_altera(self):
        self.falha("não é de um arquivo de produto que a PR altera", registro(mutantes=[mutante(), mutante(arquivo="backend/outro.py")]))
        self.falha("não é de um arquivo de produto que a PR altera", registro(mutantes=[mutante(), mutante(arquivo=TESTE)]))

    def test_mutante_sem_linha(self):
        for linha in (None, 0, -3, "12", True, 1.5):
            with self.subTest(linha=linha):
                self.falha("não diz a linha", registro(mutantes=[mutante(linha=linha)]))

    def test_mutante_sem_troca(self):
        for de, para in (("<=", "<="), ("", "<"), (" ", "<"), (None, "<"), ("<=", None)):
            with self.subTest(de=de, para=para):
                self.falha("não diz a troca", registro(mutantes=[mutante(de=de, para=para)]))

    def test_troca_por_nada_vale(self):
        self.passa(registro(mutantes=[mutante(de="not ", para="")]))

    def test_teste_citado_tem_de_ser_arquivo_de_teste_da_mesma_parte(self):
        for teste in ("", PRODUTO, "backend/tests/apoio.py::test_x", TESTE_DA_TELA):
            with self.subTest(teste=teste):
                self.falha("não cita um arquivo de teste da mesma parte", registro(mutantes=[mutante(teste=teste)]))

    def test_teste_da_tela_para_produto_da_tela(self):
        self.falha(
            "não cita um arquivo de teste da mesma parte",
            registro(mutantes=[mutante(arquivo=TELA, teste=TESTE)]), arquivos=[TELA],
        )

    def test_teste_sem_caso_vale(self):
        self.passa(registro(mutantes=[mutante(teste=TESTE)]))


class OsSobreviventes(RegistroEstruturado):
    JUSTIFICADO = {"mutante": "backend/conta.py:12 ReplaceTrueWithFalse #0", "porque": "o valor só muda o texto do log, nada lê"}

    def test_ate_o_maximo_passa(self):
        self.passa(registro(sobreviventes_justificados=[self.JUSTIFICADO] * 3))

    def test_acima_do_maximo(self):
        self.falha("justifica 4 mutantes sobreviventes; o máximo é 3", registro(sobreviventes_justificados=[self.JUSTIFICADO] * 4))

    def test_sem_mutante_ou_sem_motivo(self):
        for mudanca in ({"mutante": ""}, {"porque": "equivalente"}):
            with self.subTest(mudanca=mudanca):
                self.falha("sobrevivente justificado sem", registro(sobreviventes_justificados=[{**self.JUSTIFICADO, **mudanca}]))

    def test_tem_de_ser_lista_de_objetos(self):
        self.falha("não é uma lista de objetos", registro(sobreviventes_justificados="nenhum"))
        self.falha("não é uma lista de objetos", registro(sobreviventes_justificados=["nenhum"]))

    def test_campo_ausente_vale_como_nenhum(self):
        dados = registro()
        del dados["sobreviventes_justificados"]
        self.passa(dados)


class AListaDaMain(unittest.TestCase):
    def test_as_regras_tem_identidade_unica_pergunta_e_as_duas_marcas(self):
        regras = registro_estruturado.carregar_regras()
        identidades = [regra["id"] for regra in regras]
        self.assertEqual(identidades, [f"R{numero:02d}" for numero in range(1, len(regras) + 1)])
        self.assertGreaterEqual(len(regras), 10)
        for uma in regras:
            self.assertGreater(len(uma["pergunta"]), 30, uma)
            self.assertIsInstance(uma["pede_onde"], bool)
            self.assertIsInstance(uma["pode_nao_se_aplicar"], bool)

    def test_o_arquivo_das_regras_esta_escrito_do_jeito_dos_freios(self):
        arquivo = registro_estruturado.RAIZ_PADRAO / registro_estruturado.REGRAS
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        self.assertEqual(arquivo.read_text(encoding="utf-8"), json.dumps(dados, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(dados["formato"], "regras-da-revisao/1")


if __name__ == "__main__":
    unittest.main()
