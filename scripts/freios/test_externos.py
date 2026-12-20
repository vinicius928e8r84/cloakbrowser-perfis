import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.freios import externos
from scripts.freios.apoio_de_teste import contexto_de_memoria
from scripts.freios.contexto import Entrada


def ferramenta(codigo, quando_existe=("ferramenta.toml",), comando=None):
    return {
        "nome": "falsa",
        "quando_existe": list(quando_existe),
        "comando": comando or [sys.executable, "-c", codigo],
        "alvo_tudo": ["pasta"],
        "extensoes": [".py"],
    }


class TesteDeFerramentasExternas(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.raiz = Path(self.pasta.name)

    def contexto(self, ferramentas, execucao="tudo", arquivos=None):
        ctx = contexto_de_memoria(arquivos or {}, raiz=self.raiz)
        ctx.limites = {**ctx.limites, "ferramentas": ferramentas}
        ctx.execucao = execucao
        return ctx

    def configurar(self):
        (self.raiz / "ferramenta.toml").write_text("x", encoding="utf-8")

    def test_sem_configuracao_pula_e_avisa(self):
        ctx = self.contexto([ferramenta("import sys; sys.exit(1)")])
        self.assertEqual(externos.verificar(ctx), [])
        self.assertEqual(len(ctx.avisos), 1)
        self.assertIn("pulado", ctx.avisos[0])

    def test_configurada_e_passando_nao_tem_achado(self):
        self.configurar()
        self.assertEqual(externos.verificar(self.contexto([ferramenta("pass")])), [])

    def test_configurada_e_falhando_mostra_a_saida(self):
        self.configurar()
        codigo = "import sys; print('erro na linha 3'); sys.exit(1)"
        achados = externos.verificar(self.contexto([ferramenta(codigo)]))
        self.assertEqual(len(achados), 1)
        self.assertIn("erro na linha 3", achados[0].detalhe)

    def test_configurada_com_comando_ausente_falha(self):
        self.configurar()
        achados = externos.verificar(self.contexto([ferramenta("", comando=["comando-que-nao-existe-aqui"])]))
        self.assertEqual(len(achados), 1)
        self.assertIn("não foi encontrado", achados[0].detalhe)

    def test_sem_dependencias_instaladas_pula_e_diz_como_instalar(self):
        self.configurar()
        item = {**ferramenta("import sys; sys.exit(1)"), "instalado_em": "node_modules", "instalar": "npm ci"}
        ctx = self.contexto([item])
        self.assertEqual(externos.verificar(ctx), [])
        self.assertIn("npm ci", ctx.avisos[0])
        (self.raiz / "node_modules").mkdir()
        self.assertEqual(len(externos.verificar(self.contexto([item]))), 1)

    def test_no_commit_recebe_so_os_arquivos_da_extensao(self):
        self.configurar()
        codigo = "import sys; print(sys.argv[1:]); sys.exit(1)"
        ctx = self.contexto([ferramenta(codigo)], execucao="commit")
        ctx.alvos = [Entrada("a.py"), Entrada("b.md"), Entrada("c.py")]
        achados = externos.verificar(ctx)
        self.assertIn("['a.py', 'c.py']", achados[0].detalhe)

    def test_no_commit_sem_arquivos_da_extensao_nao_roda(self):
        self.configurar()
        ctx = self.contexto([ferramenta("import sys; sys.exit(1)")], execucao="commit")
        ctx.alvos = [Entrada("b.md")]
        self.assertEqual(externos.verificar(ctx), [])

    def test_arquivo_da_pasta_dos_freios_vem_dos_freios_que_estao_rodando(self):
        casa = externos.RAIZ_PADRAO
        self.assertNotEqual(Path(self.raiz).resolve(), casa)
        ctx = self.contexto([])
        self.assertEqual(externos._onde(ctx, "scripts/freios/ruff.toml"), casa / "scripts/freios/ruff.toml")
        self.assertEqual(externos._onde(ctx, "scripts/freios"), casa / "scripts/freios")
        self.assertEqual(externos._onde(ctx, "scripts/freios-falsos/ruff.toml"), self.raiz / "scripts/freios-falsos/ruff.toml")
        self.assertEqual(externos._onde(ctx, "ferramenta.toml"), self.raiz / "ferramenta.toml")

    def com_outra_porta(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        porta = Path(pasta.name)
        remendo = mock.patch.object(externos, "RAIZ_PADRAO", porta)
        remendo.start()
        self.addCleanup(remendo.stop)
        return porta

    def instalada_na_pasta_dos_freios(self):
        self.configurar()
        return {**ferramenta("import sys; print('rodou'); sys.exit(1)"), "instalado_em": "scripts/freios/node_modules", "instalar": "npm ci"}

    def test_dependencia_instalada_so_nos_freios_que_estao_rodando_conta_como_instalada(self):
        porta = self.com_outra_porta()
        (porta / "scripts" / "freios" / "node_modules").mkdir(parents=True)
        ctx = self.contexto([self.instalada_na_pasta_dos_freios()])
        achados = externos.verificar(ctx)
        self.assertEqual(ctx.avisos, [])
        self.assertEqual(len(achados), 1)
        self.assertIn("rodou", achados[0].detalhe)

    def test_dependencia_instalada_so_no_repo_conferido_nao_conta_como_instalada(self):
        self.com_outra_porta()
        (self.raiz / "scripts" / "freios" / "node_modules").mkdir(parents=True)
        ctx = self.contexto([self.instalada_na_pasta_dos_freios()])
        self.assertEqual(externos.verificar(ctx), [])
        self.assertEqual(len(ctx.avisos), 1)
        self.assertIn("dependências não instaladas, pulado", ctx.avisos[0])

    def test_o_comando_recebe_a_configuracao_dos_freios_que_estao_rodando_e_o_alvo_do_repo_conferido(self):
        (self.raiz / "scripts" / "freios").mkdir(parents=True)
        (self.raiz / "scripts" / "freios" / "ruff.toml").write_text("x", encoding="utf-8")
        codigo = "import os, sys; print(sys.argv[1:], os.getcwd()); sys.exit(1)"
        item = ferramenta(codigo, quando_existe=("scripts/freios/ruff.toml",))
        item["comando"] += ["--config", "scripts/freios/ruff.toml", "--prefix", "scripts/freios"]
        detalhe = externos.verificar(self.contexto([item]))[0].detalhe
        casa = externos.RAIZ_PADRAO
        self.assertIn(repr(["--config", str(casa / "scripts/freios/ruff.toml"), "--prefix", str(casa / "scripts/freios"), "pasta"]), detalhe)
        self.assertIn(str(Path(self.raiz).resolve()), detalhe)

    def com_pastas_locais(self, arquivos=None, links=None):
        self.configurar()
        codigo = "import sys; print(sys.argv[1:]); sys.exit(1)"
        item = {**ferramenta(codigo), "opcao_de_exclusao": "--fora", "pastas_locais": ["debug", ".plans"]}
        ctx = contexto_de_memoria(arquivos or {}, links=links, raiz=self.raiz)
        ctx.limites = {**ctx.limites, "ferramentas": [item]}
        return externos.verificar(ctx)[0].detalhe

    def test_pasta_local_sem_arquivo_rastreado_fica_fora_pelo_caminho_inteiro(self):
        raiz = self.raiz.resolve()
        esperado = ["--fora", str(raiz / "debug"), "--fora", str(raiz / ".plans"), "pasta"]
        self.assertIn(repr(esperado), self.com_pastas_locais())

    def test_pasta_local_com_arquivo_rastreado_e_conferida(self):
        raiz = self.raiz.resolve()
        detalhe = self.com_pastas_locais({"debug/dentro/a.py": "x = 1\n"})
        self.assertIn(repr(["--fora", str(raiz / ".plans"), "pasta"]), detalhe)

    def test_link_rastreado_com_o_nome_da_pasta_local_e_conferido(self):
        raiz = self.raiz.resolve()
        detalhe = self.com_pastas_locais(links={".plans": "backend"})
        self.assertIn(repr(["--fora", str(raiz / "debug"), "pasta"]), detalhe)

    def test_sem_a_opcao_de_exclusao_nenhuma_pasta_fica_fora(self):
        self.configurar()
        codigo = "import sys; print(sys.argv[1:]); sys.exit(1)"
        item = {**ferramenta(codigo), "pastas_locais": ["debug"]}
        self.assertIn(repr(["pasta"]), externos.verificar(self.contexto([item]))[0].detalhe)

    def test_a_configuracao_do_repo_lista_ruff_e_eslint(self):
        ctx = contexto_de_memoria({})
        self.assertEqual([f["nome"] for f in ctx.limites["ferramentas"]], ["ruff", "eslint"])


if __name__ == "__main__":
    unittest.main()
