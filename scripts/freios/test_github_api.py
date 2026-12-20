import base64
import contextlib
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from scripts.freios import registro_da_pr
from scripts.freios.ci_de_teste import corridas_boas
from scripts.freios.ci_exigido import ARQUIVO_DA_QUALIDADE, ARQUIVO_DA_VERIFICACAO, ARQUIVO_DOS_TESTES_NA_BASE
from scripts.freios.github_api import Cliente, ErroDoGitHub, Postado, corpos_em_ordem, foi_editado, ler_pr, ponto_de_saida_e_commits, registros_em_ordem

HEAD = "c" * 40
REPO = "dono/repo"
DONO = "vinicius928e8r84"
COLABORADOR = "colaborador"
SAIDA = "e" * 40
REVISAO = f"Veredito: CLEAN\nHead: {HEAD}\nAutor: agente-a\nRevisor: agente-b\nRisco: BAIXA\n"
CORPO = f"Atenção: BAIXA\nCategoria: freio\nCloses https://github.com/{REPO}/issues/1\n"


class Servidor:
    def __init__(self, rotas):
        self.rotas = rotas
        self.pedidos = []
        servidor = self

        class Atendente(BaseHTTPRequestHandler):
            def responder(self):
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho).decode("utf-8") if tamanho else None
                servidor.pedidos.append((self.command, self.path, corpo, self.headers.get("Authorization")))
                chave = self.path.split("?")[0]
                if chave not in servidor.rotas:
                    self.send_response(404)
                    self.end_headers()
                    return
                dados = json.dumps(servidor.rotas[chave]).encode("utf-8")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(dados)

            do_GET = do_POST = do_PATCH = responder

            def log_message(self, *argumentos):
                return None

        self.http = HTTPServer(("127.0.0.1", 0), Atendente)
        self.url = f"http://127.0.0.1:{self.http.server_port}"

    def __enter__(self):
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *erro):
        self.http.shutdown()
        self.http.server_close()


def rotas_da_pr(arquivos, autor=DONO):
    return {
        f"/repos/{REPO}/pulls/7": {"body": CORPO, "head": {"sha": HEAD}, "user": {"login": autor}, "base": {"ref": "main"}},
        f"/repos/{REPO}/issues/7/comments": [
            {"body": REVISAO, "author_association": "OWNER", "created_at": "2026-01-02T00:00:00Z", "user": {"login": DONO}},
            {"body": "fingi ser revisão", "author_association": "NONE", "created_at": "2026-01-03T00:00:00Z", "user": {"login": "x"}},
        ],
        f"/repos/{REPO}/pulls/7/reviews": [],
        f"/repos/{REPO}/pulls/7/files": arquivos,
        f"/repos/{REPO}/commits/{HEAD}/check-runs": {"check_runs": corridas_boas(HEAD)},
        f"/repos/{REPO}/actions/runs": {"workflow_runs": [
            {"path": caminho, "event": "pull_request", "head_sha": HEAD}
            for caminho in (ARQUIVO_DA_QUALIDADE, ARQUIVO_DA_VERIFICACAO, ARQUIVO_DOS_TESTES_NA_BASE)
        ]},
    }


def ambiente(servidor, **extra):
    return {
        "GITHUB_API_URL": servidor.url,
        "GITHUB_REPOSITORY": REPO,
        "GITHUB_TOKEN": "segredo",
        "PR": "7",
        "HEAD": HEAD,
        **extra,
    }


def rodar_main(env):
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        codigo = registro_da_pr.main(env)
    return codigo, saida.getvalue()


class LeituraDoGitHub(unittest.TestCase):
    def test_le_corpo_head_autor_arquivos_e_so_registros_de_quem_pode(self):
        arquivos = [{"filename": "novo.py", "previous_filename": "velho.py"}]
        with Servidor(rotas_da_pr(arquivos)) as servidor:
            pr = ler_pr(Cliente(ambiente(servidor)), "7")
        self.assertEqual(pr["head"], HEAD)
        self.assertEqual(pr["autor"], DONO)
        self.assertEqual(pr["registros"], [REVISAO])
        self.assertEqual(pr["postados"], [Postado(DONO, REVISAO, False)])
        self.assertEqual(pr["arquivos"], ["novo.py", "velho.py"])
        self.assertEqual(pr["apagados"], ["velho.py"])
        self.assertEqual(pr["ramo_base"], "main")

    def test_arquivo_apagado_e_nome_antigo_contam_como_sumidos(self):
        arquivos = [{"filename": "a.py", "status": "removed"}, {"filename": "b.py", "status": "modified"}]
        with Servidor(rotas_da_pr(arquivos)) as servidor:
            pr = ler_pr(Cliente(ambiente(servidor)), "7")
        self.assertEqual(pr["apagados"], ["a.py"])

    def test_ponto_de_saida_e_commits_da_pr(self):
        rotas = {
            f"/repos/{REPO}/compare/main...{HEAD}": {"merge_base_commit": {"sha": SAIDA}},
            f"/repos/{REPO}/pulls/7/commits": [{"sha": "1" * 40}, {"sha": HEAD}],
        }
        with Servidor(rotas) as servidor:
            lido = ponto_de_saida_e_commits(Cliente(ambiente(servidor)), "7", "main", HEAD)
        self.assertEqual(lido, {"base": SAIDA, "commits": ["1" * 40, HEAD]})

    def test_ramo_base_com_barra_vai_escapado(self):
        rotas = {f"/repos/{REPO}/compare/a%2Fb...{HEAD}": {"merge_base_commit": {"sha": SAIDA}}, f"/repos/{REPO}/pulls/7/commits": []}
        with Servidor(rotas) as servidor:
            lido = ponto_de_saida_e_commits(Cliente(ambiente(servidor)), "7", "a/b", HEAD)
        self.assertEqual(lido["base"], SAIDA)

    def test_comparacao_sem_ponto_de_saida_e_erro(self):
        rotas = {f"/repos/{REPO}/compare/main...{HEAD}": {}, f"/repos/{REPO}/pulls/7/commits": []}
        with Servidor(rotas) as servidor:
            with self.assertRaisesRegex(ErroDoGitHub, "de que ponto de main"):
                ponto_de_saida_e_commits(Cliente(ambiente(servidor)), "7", "main", HEAD)

    def test_manda_o_token_como_bearer(self):
        with Servidor(rotas_da_pr([])) as servidor:
            ler_pr(Cliente(ambiente(servidor)), "7")
        self.assertTrue(all(pedido[3] == "Bearer segredo" for pedido in servidor.pedidos))

    def test_erro_http_vira_erro_do_github(self):
        with Servidor({}) as servidor:
            with self.assertRaisesRegex(ErroDoGitHub, "404"):
                Cliente(ambiente(servidor)).pedir("GET", "pulls/7")

    def test_registros_em_ordem_de_data_com_quem_postou(self):
        registros = [
            {"body": "depois", "author_association": "OWNER", "created_at": "2026-02-01", "user": {"login": "a"}},
            {"body": "antes", "author_association": "MEMBER", "submitted_at": "2026-01-01", "user": {"login": "b"}},
        ]
        self.assertEqual(registros_em_ordem(registros), [Postado("b", "antes"), Postado("a", "depois")])

    def test_registros_em_ordem_de_data(self):
        registros = [
            {"body": "depois", "author_association": "OWNER", "created_at": "2026-02-01"},
            {"body": "antes", "author_association": "MEMBER", "submitted_at": "2026-01-01"},
            {"body": "de fora", "author_association": "NONE", "created_at": "2026-01-01"},
        ]
        self.assertEqual(corpos_em_ordem(registros), ["antes", "depois"])

    def test_comentario_editado_depois_de_postado_e_marcado(self):
        self.assertFalse(foi_editado({"created_at": "2026-01-01T10:00:00Z", "updated_at": "2026-01-01T10:00:00Z"}))
        self.assertTrue(foi_editado({"created_at": "2026-01-01T10:00:00Z", "updated_at": "2026-01-02T10:00:00Z"}))
        self.assertFalse(foi_editado({"submitted_at": "2026-01-01T10:00:00Z"}))
        registros = [{"body": "x", "author_association": "OWNER", "created_at": "1", "updated_at": "2", "user": {"login": "a"}}]
        self.assertEqual(registros_em_ordem(registros), [Postado("a", "x", True)])

    def test_rodadas_da_suite_dizem_arquivo_evento_e_head(self):
        rotas = {f"/repos/{REPO}/actions/runs": {"workflow_runs": [
            {"path": ".github/workflows/a.yml@refs/heads/main", "event": "push", "head_sha": HEAD, "id": 9}, {"event": None},
        ]}}
        with Servidor(rotas) as servidor:
            cliente = Cliente(ambiente(servidor))
            rodadas = cliente.rodadas_da_suite(77)
        self.assertEqual(rodadas[0], {"path": ".github/workflows/a.yml", "event": "push", "head_sha": HEAD})
        self.assertEqual(rodadas[1], {"path": "", "event": None, "head_sha": None})
        self.assertIn("/actions/runs?check_suite_id=77&per_page=100", servidor.pedidos[0][1])

    def test_texto_do_arquivo_so_vale_em_base64(self):
        conteudo = base64.b64encode("olá\n".encode()).decode()
        rotas = {
            f"/repos/{REPO}/contents/a.py": {"encoding": "base64", "content": conteudo},
            f"/repos/{REPO}/contents/b.py": {"encoding": "none", "content": conteudo},
            f"/repos/{REPO}/contents/c.py": {"content": conteudo},
            f"/repos/{REPO}/contents/d.py": [],
        }
        with Servidor(rotas) as servidor:
            cliente = Cliente(ambiente(servidor))
            lidos = [cliente.texto_do_arquivo(nome, HEAD) for nome in ("a.py", "b.py", "c.py", "d.py", "e.py")]
        self.assertEqual(lidos, ["olá\n", None, None, None, None])

    def test_registro_sem_usuario_ou_sem_corpo_vem_vazio_e_nao_derruba(self):
        registros = [{"author_association": "OWNER", "created_at": "1", "user": None}]
        self.assertEqual(registros_em_ordem(registros), [Postado("", "")])

    def test_corridas_do_commit_paginam_e_texto_do_arquivo_decodifica(self):
        pagina_1 = {"check_runs": [{"id": n} for n in range(100)]}
        pagina_2 = {"check_runs": [{"id": 100}]}

        class Falso(Cliente):
            def __init__(self):
                self.chamadas = []

            def pedir(self, metodo, caminho, corpo=None):
                self.chamadas.append(caminho)
                return pagina_1 if caminho.endswith("page=1") else pagina_2

        falso = Falso()
        self.assertEqual(len(falso.corridas_do_commit(HEAD)), 101)
        self.assertEqual(len(falso.chamadas), 2)
        self.assertIn(f"commits/{HEAD}/check-runs", falso.chamadas[0])

    def test_texto_do_arquivo(self):
        import base64

        conteudo = base64.b64encode("olá\n".encode()).decode()
        rotas = {
            f"/repos/{REPO}/contents/a/b.py": {"encoding": "base64", "content": conteudo},
            f"/repos/{REPO}/contents/dir": [{"name": "x"}],
        }
        with Servidor(rotas) as servidor:
            cliente = Cliente(ambiente(servidor))
            self.assertEqual(cliente.texto_do_arquivo("a/b.py", HEAD), "olá\n")
            self.assertIsNone(cliente.texto_do_arquivo("nao/existe.py", HEAD))
            self.assertIsNone(cliente.texto_do_arquivo("dir", HEAD))
            self.assertIn(f"/repos/{REPO}/contents/a/b.py?ref={HEAD}", [pedido[1] for pedido in servidor.pedidos])

    def test_erro_que_nao_e_404_na_leitura_do_arquivo_sobe(self):
        with Servidor({}) as servidor:
            cliente = Cliente(ambiente(servidor))
            cliente.pedir = lambda *a, **k: (_ for _ in ()).throw(ErroDoGitHub("x", 500))
            with self.assertRaises(ErroDoGitHub):
                cliente.texto_do_arquivo("a.py", HEAD)

    def test_quem_sou_le_o_usuario_do_token_fora_do_repositorio(self):
        with Servidor({"/user": {"login": "kyph"}}) as servidor:
            self.assertEqual(Cliente(ambiente(servidor)).quem_sou(), "kyph")
        with Servidor({"/user": {}}) as servidor:
            self.assertEqual(Cliente(ambiente(servidor)).quem_sou(), "")

    def test_pagina_ate_o_lote_incompleto(self):
        cheio = [{"n": i} for i in range(100)]
        chamadas = []

        class Falso(Cliente):
            def __init__(self):
                pass

            def pedir(self, metodo, caminho, corpo=None):
                chamadas.append(caminho)
                return cheio if caminho.endswith("&page=1") else [{"n": 100}]

        self.assertEqual(len(Falso().todas("x")), 101)
        self.assertEqual(len(chamadas), 2)


class MainDoRegistro(unittest.TestCase):
    def test_passa_com_a_pr_valida(self):
        with Servidor(rotas_da_pr([{"filename": "README.md"}])) as servidor:
            codigo, saida = rodar_main(ambiente(servidor))
        self.assertEqual(codigo, 0, saida)
        self.assertIn("registro da PR ok", saida)

    def test_falha_com_caminho_sensivel_e_corpo_baixa(self):
        with Servidor(rotas_da_pr([{"filename": ".github/workflows/freios.yml"}])) as servidor:
            codigo, saida = rodar_main(ambiente(servidor))
        self.assertEqual(codigo, 1, saida)
        self.assertIn("caminho sensível", saida)

    def test_head_que_mudou_durante_a_execucao(self):
        with Servidor(rotas_da_pr([])) as servidor:
            codigo, saida = rodar_main(ambiente(servidor, HEAD="d" * 40))
        self.assertEqual(codigo, 1)
        self.assertIn("um commit novo chegou", saida)

    def test_pr_de_colaborador_sem_registro_estruturado_reprova(self):
        rotas = rotas_da_pr([{"filename": "README.md"}], autor=COLABORADOR)
        rotas[f"/repos/{REPO}/compare/main...{HEAD}"] = {"merge_base_commit": {"sha": SAIDA}}
        rotas[f"/repos/{REPO}/pulls/7/commits"] = [{"sha": HEAD}]
        rotas[f"/repos/{REPO}/commits/{HEAD}/check-runs"] = {"check_runs": []}
        with Servidor(rotas) as servidor:
            codigo, saida = rodar_main(ambiente(servidor))
        self.assertEqual(codigo, 1, saida)
        self.assertIn("não traz o bloco estruturado", saida)
        self.assertIn("não rodou neste head", saida)

    def test_pr_de_colaborador_sem_ponto_de_saida_nao_passa(self):
        with Servidor(rotas_da_pr([{"filename": "README.md"}], autor=COLABORADOR)) as servidor:
            codigo, saida = rodar_main(ambiente(servidor))
        self.assertEqual(codigo, 2, saida)

    def test_uso_errado_sai_com_2(self):
        codigo, saida = rodar_main({"PR": "x"})
        self.assertEqual(codigo, 2)
        self.assertIn("uso:", saida)

    def test_github_fora_do_ar_sai_com_2(self):
        with Servidor({}) as servidor:
            codigo, saida = rodar_main(ambiente(servidor))
        self.assertEqual(codigo, 2)
        self.assertIn("Não consegui ler a PR 7", saida)


if __name__ == "__main__":
    unittest.main()
