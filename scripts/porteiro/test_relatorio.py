import unittest

from scripts.porteiro import relatorio
from scripts.porteiro.antigos import FALHA, Pedido

LIMITES = {"cobertura_das_linhas_novas": 90, "mutantes_mortos": 80}


def mutacao(mortos, vivos, **extras):
    return {"achados": mortos + vivos, "julgados": mortos + vivos, "mortos": mortos, "vivos": vivos, "fora_da_conta": 0, "sobreviventes": [], "erros": [], **extras}


class Pisos(unittest.TestCase):
    def test_no_piso_exato_passa_e_logo_abaixo_nao(self):
        no_piso = {"cobertura": {"linhas": 10, "cobertas": 9, "faltam": {}}, "mutacao": mutacao(8, 2)}
        self.assertEqual([p["passou"] for p in relatorio.pisos(no_piso, LIMITES)], [True, True])
        abaixo = {"cobertura": {"linhas": 100, "cobertas": 89, "faltam": {}}, "mutacao": mutacao(79, 21)}
        pisos = relatorio.pisos(abaixo, LIMITES)
        self.assertEqual([(p["nome"], p["valor"], p["piso"], p["passou"]) for p in pisos], [
            ("cobertura das linhas novas", 89.0, 90, False), ("mutantes mortos nas linhas novas", 79.0, 80, False),
        ])
        self.assertEqual([p["conta"] for p in pisos], ["89 de 100 linhas", "79 de 100 mutantes"])

    def test_o_que_esta_fora_da_conta_nao_entra_na_porcentagem(self):
        pisos = relatorio.pisos({"mutacao": mutacao(4, 1, julgados=9, fora_da_conta=4)}, LIMITES)
        self.assertEqual((pisos[0]["valor"], pisos[0]["conta"]), (80.0, "4 de 5 mutantes"))

    def test_sem_linha_nova_nem_mutante_nao_ha_piso(self):
        self.assertEqual(relatorio.pisos({}, LIMITES), [])
        self.assertEqual(relatorio.pisos({"cobertura": {"linhas": 0, "cobertas": 0, "faltam": {}}, "mutacao": mutacao(0, 0)}, LIMITES), [])

    def test_veredito_so_reprova_quando_o_modo_manda(self):
        bom, ruim = [{"passou": True}], [{"passou": True}, {"passou": False}]
        self.assertEqual(relatorio.veredito(bom, relatorio.REPROVA), relatorio.PASSOU)
        self.assertEqual(relatorio.veredito([], relatorio.REPROVA), relatorio.PASSOU)
        self.assertEqual(relatorio.veredito(ruim, relatorio.INFORMATIVO), relatorio.SO_AVISA)
        self.assertEqual(relatorio.veredito(ruim, relatorio.REPROVA), relatorio.REPROVADO)
        self.assertEqual(relatorio.veredito(ruim, "qualquer outra coisa"), relatorio.SO_AVISA)


class Texto(unittest.TestCase):
    def texto(self, resultado, modo=relatorio.INFORMATIVO):
        return relatorio.em_markdown("backend", resultado, relatorio.pisos(resultado, LIMITES), modo)

    def test_pr_que_nao_mexe_na_parte(self):
        texto = self.texto({"pedidos": [], "nada_a_conferir": True})
        self.assertIn("## Qualidade dos testes: backend", texto)
        self.assertIn("nada a conferir", texto)
        self.assertNotIn("Veredito", texto)

    def test_pedido_aparece_mesmo_quando_a_parte_nao_tem_o_que_medir(self):
        texto = self.texto({"pedidos": [Pedido(FALHA, "backend/tests/test_a.py", "test_x")], "nada_a_conferir": True})
        self.assertIn("**Precisa da aprovação do dono neste head:**", texto)
        self.assertIn(f"- {FALHA}: `backend/tests/test_a.py` (test_x)", texto)
        self.assertIn("Nenhuma linha nova de código de produto para medir.", texto)

    def test_relatorio_completo(self):
        resultado = {
            "cobertura": {"linhas": 4, "cobertas": 2, "faltam": {"backend/a.py": [3, 4]}},
            "mutacao": mutacao(1, 1, sobreviventes=[{"mutante": "backend/a.py:3 AddNot #0", "estado": "vivo"}], erros=["backend/a.py:9 X #1"]),
            "corrida_da_pr": {"falharam": ["backend/tests/test_a.py::test_ruim"]},
            "enfraquecimento": {"sorteados": 7, "a_main_matava": 5, "a_pr_deixa_viver": 2},
            "testes_da_main": {"falharam": [], "falham_tambem_na_pr": ["backend/tests/test_a.py::test_ruim"]},
            "pedidos": [],
        }
        texto = self.texto(resultado, relatorio.REPROVA)
        for trecho in (
            "Veredito dos pisos: **REPROVADO**", "| cobertura das linhas novas | 50.0% (2 de 4 linhas) | 90% | **abaixo** |",
            "- `backend/a.py`: 3, 4", "2 nas linhas novas, 2 sorteados pelo head, 1 mortos, 1 vivos, 0 fora da conta.",
            "- `backend/a.py:3 AddNot #0` (vivo)", "- `backend/a.py:9 X #1`", "não contam como matadores", "a versão da main matava 5; a versão da PR deixa viver 2.",
            "falham nas duas versões", "Nenhum teste da main sumiu, foi pulado ou enfraqueceu.",
        ):
            self.assertIn(trecho, texto)
        self.assertIn(relatorio.SO_AVISA, self.texto(resultado))

    def test_lista_longa_e_cortada_e_diz_quantos_faltam(self):
        vivos = [{"mutante": f"m{i}", "estado": "vivo"} for i in range(relatorio.MAXIMO_NA_LISTA + 5)]
        texto = self.texto({"mutacao": mutacao(0, len(vivos), sobreviventes=vivos), "pedidos": []})
        self.assertIn(f"- `m{relatorio.MAXIMO_NA_LISTA - 1}` (vivo)", texto)
        self.assertNotIn(f"`m{relatorio.MAXIMO_NA_LISTA}`", texto)
        self.assertIn("- e mais 5", texto)


if __name__ == "__main__":
    unittest.main()
