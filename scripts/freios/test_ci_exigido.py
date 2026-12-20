import unittest
from pathlib import Path

from scripts.freios import ci_exigido
from scripts.freios.ci_de_teste import TODOS, ci_verde, corrida, corridas_boas, origens_de, texto_de_mentira, troca
from scripts.freios.ci_exigido import APP_DO_ACTIONS, QUALIDADE, TESTES_NA_BASE, TRAVA
from scripts.freios.registro_da_pr import Pr, conferir
from scripts.freios.test_registro_estruturado import CONSERTO, HEAD, PRODUTO, SAIDA, TESTE
from scripts.freios.test_registro_da_pr import FECHA, REPO

TESTE_LIDO = {TESTE: texto_de_mentira(TESTE), PRODUTO: texto_de_mentira(PRODUTO)}
BACKEND = ["backend/conta.py", TESTE]
RAIZ = Path(__file__).resolve().parents[2]


class OQueAVerificacaoCobre(unittest.TestCase):
    def test_os_caminhos_e_os_sistemas_vem_do_workflow_da_main(self):
        texto = ci_exigido.texto_da_verificacao()
        self.assertEqual(
            ci_exigido.filtros_da_verificacao(texto),
            ["backend/**", "frontend/**", ".agents/skills/verify-cloakbrowser-manager/**",
             ".agents/skills/verify-trava-entre-macs/**", ".github/workflows/verificacao.yml", "app_entry.py", "run.py", "run-*",
             "packaging/**", "assets/**", "Dockerfile", "entrypoint.sh", "docker-compose.yml", "pyproject.toml"],
        )
        self.assertEqual(ci_exigido.sistemas_da_verificacao(texto), ["ubuntu-latest", "windows-latest", "macos-latest"])

    def test_workflow_sem_os_campos_e_erro_e_nao_dispensa_a_prova(self):
        with self.assertRaisesRegex(ValueError, "caminhos"):
            ci_exigido.filtros_da_verificacao("on:\n  push:\n")
        with self.assertRaisesRegex(ValueError, "sistemas"):
            ci_exigido.sistemas_da_verificacao("jobs:\n")

    def test_asteriscos_do_filtro_do_github(self):
        self.assertTrue(ci_exigido.casa_filtro("backend/**", "backend/a/b.py"))
        self.assertTrue(ci_exigido.casa_filtro("backend/*", "backend/b.py"))
        self.assertFalse(ci_exigido.casa_filtro("backend/*", "backend/a/b.py"))
        self.assertTrue(ci_exigido.casa_filtro("a?.py", "ab.py"))
        self.assertFalse(ci_exigido.casa_filtro("a?.py", "a/.py"))
        self.assertFalse(ci_exigido.casa_filtro("backend/**", "outro/backend/a.py"))
        self.assertFalse(ci_exigido.casa_filtro("a.b", "axb"))

    def test_so_a_qualidade_e_os_testes_na_base_quando_nada_do_app_muda(self):
        self.assertEqual(ci_exigido.nomes_exigidos(["README.md", "docs/a.md"]), [QUALIDADE, TESTES_NA_BASE])

    def test_o_que_roda_ou_empacota_o_app_pede_a_verificacao(self):
        for caminho in ("app_entry.py", "run.py", "run-macos.sh", "run-windows.bat", "packaging/app.spec", "Dockerfile",
                        "entrypoint.sh", "docker-compose.yml", "assets/icone.png", "pyproject.toml"):
            with self.subTest(caminho=caminho):
                self.assertEqual(ci_exigido.nomes_exigidos([caminho]), TODOS)

    def test_o_filtro_da_main_cobre_tudo_o_que_roda_o_app_da_raiz(self):
        raiz = [p.name for p in RAIZ.iterdir() if p.is_file() and p.suffix in (".py", ".sh", ".bat", ".toml", ".yml")]
        texto = ci_exigido.texto_da_verificacao()
        for nome in raiz:
            with self.subTest(arquivo=nome):
                self.assertTrue(ci_exigido.pede_a_verificacao([nome], texto))

    def test_arquivo_do_app_pede_a_verificacao_nos_tres_sistemas_e_a_trava(self):
        self.assertEqual(ci_exigido.nomes_exigidos(["frontend/src/App.tsx"]), TODOS)
        self.assertEqual(ci_exigido.nomes_exigidos(["README.md", "backend/main.py"]), TODOS)

    def test_o_nome_antigo_de_um_arquivo_renomeado_conta(self):
        self.assertEqual(ci_exigido.nomes_exigidos(["docs/novo.md", "backend/velho.py"]), TODOS)


class QuemRodaAProvaNaoMudaAPropriaProva(unittest.TestCase):
    def test_workflows_e_skills_sao_caminhos_do_dono(self):
        from scripts.freios import quem_registra

        mexidas = [".github/workflows/verificacao.yml", ".github/workflows/qualidade.yml", ".agents/skills/verify-cloakbrowser-manager/SKILL.md",
                   ".agents/skills/verify-cloakbrowser-manager/scripts/verificar.py", ".github/workflows/registro-da-pr.yml"]
        self.assertEqual(quem_registra.caminhos_do_dono(mexidas), mexidas)

    def test_o_registro_da_pr_pode_ler_os_checks(self):
        texto = (RAIZ / ".github" / "workflows" / "registro-da-pr.yml").read_text(encoding="utf-8")
        self.assertIn("checks: read", texto)

    def test_o_app_do_actions_e_o_id_conhecido(self):
        self.assertEqual(APP_DO_ACTIONS, 15368)


class SoValeOCheckDoActionsNoHeadExato(unittest.TestCase):
    def faltas(self, corridas, arquivos=BACKEND, origens=None):
        return ci_exigido.faltas_das_corridas(corridas, arquivos, HEAD, origens_de(corridas) if origens is None else origens)

    def test_tudo_verde_no_head_passa(self):
        self.assertEqual(self.faltas(corridas_boas()), [])

    def test_check_que_nao_rodou(self):
        faltas = self.faltas([c for c in corridas_boas() if c["name"] != QUALIDADE])
        self.assertEqual(len(faltas), 1)
        self.assertIn(f'"{QUALIDADE}" do GitHub Actions não rodou', faltas[0])

    def test_nenhuma_corrida_nao_passa(self):
        self.assertEqual(len(self.faltas([])), len(TODOS))

    def test_check_vermelho_nao_passa(self):
        for conclusao in ("failure", "cancelled", "skipped", None):
            with self.subTest(conclusao=conclusao):
                faltas = self.faltas(troca(corridas_boas(), "Verificação (windows-latest)", conclusion=conclusao))
                self.assertEqual(len(faltas), 1)
                self.assertIn(f"terminou {conclusao} neste head", faltas[0])

    def test_check_em_andamento_nao_passa(self):
        faltas = self.faltas(troca(corridas_boas(), QUALIDADE, status="in_progress", conclusion=None))
        self.assertIn("ainda não terminou", faltas[0])

    def test_corrida_de_cabeca_antiga_nao_vale(self):
        faltas = self.faltas([corrida(n["name"], head=CONSERTO) for n in corridas_boas()])
        self.assertEqual(len(faltas), len(TODOS))

    def test_check_run_falso_de_outro_app_nao_vale(self):
        falso = [corrida(nome, 100 + i, app=424242) for i, nome in enumerate(TODOS)]
        self.assertEqual(len(self.faltas(falso)), len(TODOS))
        misturado = [{**c, "app": {"id": 424242}} if c["name"] == TRAVA else c for c in corridas_boas()]
        self.assertEqual(len(self.faltas(misturado)), 1)

    def test_check_run_sem_app_nao_vale(self):
        sem_app = [{**c, "app": None} for c in corridas_boas()]
        self.assertEqual(len(self.faltas(sem_app)), len(TODOS))

    def test_status_de_commit_com_o_mesmo_nome_nao_e_check_run(self):
        status = [{"context": nome, "state": "success"} for nome in TODOS]
        self.assertEqual(len(self.faltas(status, origens={})), len(TODOS))

    def test_vale_a_corrida_mais_nova_do_mesmo_nome(self):
        refeita = corridas_boas() + [corrida(QUALIDADE, 99, conclusao="failure")]
        self.assertIn("terminou failure", self.faltas(refeita)[0])
        verde_depois = [corrida(QUALIDADE, 0, conclusao="failure")] + corridas_boas()
        self.assertEqual(self.faltas(verde_depois), [])

    def test_so_a_qualidade_e_os_testes_na_base_bastam_quando_nada_do_app_muda(self):
        basicos = [c for c in corridas_boas() if c["name"] in (QUALIDADE, TESTES_NA_BASE)]
        self.assertEqual(self.faltas(basicos, ["README.md"]), [])
        self.assertEqual(len(self.faltas(basicos, BACKEND)), len(TODOS) - 2)

    def test_os_testes_na_base_sao_exigidos_sempre(self):
        faltas = self.faltas([c for c in corridas_boas() if c["name"] != TESTES_NA_BASE], ["README.md"])
        self.assertIn(f'"{TESTES_NA_BASE}" do GitHub Actions não rodou', faltas[0])


class SoValeOCheckQueVemDoWorkflowDaPr(unittest.TestCase):
    def faltas(self, origens, nome=QUALIDADE):
        return ci_exigido.falta_da_corrida(corridas_boas(), nome, HEAD, origens)

    def origem(self, nome=QUALIDADE, **mudancas):
        corridas = corridas_boas()
        base = origens_de(corridas)
        suite = next(c["check_suite"]["id"] for c in corridas if c["name"] == nome)
        base[suite] = [{**base[suite][0], **mudancas}]
        return base

    def test_workflow_certo_em_pull_request_no_head_passa(self):
        for nome in TODOS:
            with self.subTest(nome=nome):
                self.assertIsNone(self.faltas(origens_de(corridas_boas()), nome))

    def test_check_run_criado_por_workflow_de_push_nao_vale(self):
        faltas = self.faltas(self.origem(event="push"))
        self.assertIn("não vem do workflow .github/workflows/qualidade.yml rodado por pull_request", faltas)

    def test_check_run_de_outro_workflow_nao_vale(self):
        self.assertIn("não vem do workflow", self.faltas(self.origem(path=".github/workflows/forjar.yml")))
        self.assertIn("não vem do workflow", self.faltas(self.origem(TRAVA, path=".github/workflows/qualidade.yml"), TRAVA))

    def test_workflow_de_outro_head_nao_vale(self):
        self.assertIn("não vem do workflow", self.faltas(self.origem(head_sha=CONSERTO)))

    def test_sem_origem_conhecida_nao_vale(self):
        self.assertIn("não vem do workflow", self.faltas({}))
        self.assertIn("não vem do workflow", self.faltas(None))
        self.assertIn("não vem do workflow", self.faltas({1001: []}))

    def test_o_check_de_verdade_vale_mesmo_com_um_forjado_ao_lado(self):
        corridas = corridas_boas() + [corrida(QUALIDADE, 99, conclusao="failure")]
        corridas[-1]["check_suite"] = {"id": 5000}
        origens = {**origens_de(corridas_boas()), 5000: [{"path": "x.yml", "event": "push", "head_sha": HEAD}]}
        self.assertIsNone(ci_exigido.falta_da_corrida(corridas, QUALIDADE, HEAD, origens))

    def test_so_as_suites_que_importam_sao_conferidas(self):
        corridas = corridas_boas() + [corrida("Outro", 77)]
        self.assertEqual(ci_exigido.suites_a_conferir(corridas, ["README.md"], HEAD), [1001, 1002])
        self.assertEqual(ci_exigido.suites_a_conferir(corridas, BACKEND, HEAD), [1001, 1002, 1003, 1004, 1005, 1006])
        sem_suite = [{**c, "check_suite": None} for c in corridas_boas()] + [{**corrida(QUALIDADE, 8), "check_suite": {"id": True}}]
        self.assertEqual(ci_exigido.suites_a_conferir(sem_suite, BACKEND, HEAD), [])


class AProvaComoQuemUsaOApp(unittest.TestCase):
    def registro(self, resposta):
        return {"regras": [{"id": "R14", "resposta": "ok"}, {"id": "R15", "resposta": resposta}]}

    def test_r15_tem_de_ser_ok_quando_a_verificacao_cobre(self):
        self.assertIsNone(ci_exigido.falta_da_prova_do_usuario(self.registro("ok"), BACKEND))
        self.assertIsNone(ci_exigido.falta_da_prova_do_usuario(self.registro(" OK "), BACKEND))
        for resposta in ("nao_se_aplica", "", None):
            with self.subTest(resposta=resposta):
                self.assertIn("regra R15", ci_exigido.falta_da_prova_do_usuario(self.registro(resposta), BACKEND))

    def test_registro_sem_r15_falha_e_sem_o_que_a_verificacao_cobre_nao_pede(self):
        self.assertIn("regra R15", ci_exigido.falta_da_prova_do_usuario({"regras": []}, BACKEND))
        self.assertIn("regra R15", ci_exigido.falta_da_prova_do_usuario({"regras": ["x"]}, BACKEND))
        self.assertIsNone(ci_exigido.falta_da_prova_do_usuario(self.registro("nao_se_aplica"), ["README.md"]))
        self.assertIsNone(ci_exigido.falta_da_prova_do_usuario(None, BACKEND))

    def test_a_regra_e_a_da_prova_real_na_lista_da_main(self):
        from scripts.freios import registro_estruturado

        regra = next(r for r in registro_estruturado.carregar_regras() if r["id"] == ci_exigido.REGRA_DA_PROVA)
        self.assertIn("prova real", regra["pergunta"].lower())


class OsTestesCitadosExistem(unittest.TestCase):
    def registro(self, *testes):
        return {"mutantes": [{"teste": teste, "arquivo": PRODUTO, "linha": 12, "de": "<="} for teste in testes]}

    def test_arquivo_e_caso_que_existem(self):
        registro = self.registro(f"{TESTE}::test_limite")
        self.assertEqual(ci_exigido.faltas_dos_testes_citados(registro, TESTE_LIDO), [])

    def test_arquivo_que_nao_existe(self):
        faltas = ci_exigido.faltas_dos_testes_citados(self.registro(f"{TESTE}::test_limite"), {TESTE: None})
        self.assertIn("não existe neste head", faltas[0])
        faltas = ci_exigido.faltas_dos_testes_citados(self.registro("x.py::t"), {})
        self.assertEqual(len(faltas), 2)
        self.assertIn("não existe neste head", faltas[0])

    def test_caso_que_nao_esta_no_arquivo(self):
        faltas = ci_exigido.faltas_dos_testes_citados(self.registro(f"{TESTE}::test_outro"), TESTE_LIDO)
        self.assertIn("\"test_outro\"", faltas[0])
        self.assertIn(TESTE, faltas[0])

    def test_caso_com_classe_e_parametro(self):
        registro = self.registro(f"{TESTE}::Classe::test_limite[1-2]")
        self.assertEqual(ci_exigido.faltas_dos_testes_citados(registro, TESTE_LIDO), [])

    def test_sem_caso_basta_o_arquivo_e_citacao_repetida_conta_uma_vez(self):
        registro = self.registro(TESTE, TESTE, "y.py::a", "y.py::a")
        faltas = ci_exigido.faltas_dos_testes_citados(registro, TESTE_LIDO)
        self.assertEqual(len(faltas), 1)

    def test_registro_sem_mutante_ou_com_item_torto(self):
        self.assertEqual(ci_exigido.faltas_dos_testes_citados(None, {}), [])
        self.assertEqual(ci_exigido.faltas_dos_testes_citados({"mutantes": ["torto"]}, {}), ["o teste \"\" citado pelo mutante não existe neste head"])
        self.assertEqual(ci_exigido.arquivos_de_teste_citados({"mutantes": ["torto", {"teste": ""}]}), [])

    def test_arquivos_citados_sem_repetir(self):
        registro = self.registro(f"{TESTE}::a", f"{TESTE}::b", "outro.py")
        self.assertEqual(ci_exigido.arquivos_de_teste_citados(registro), [TESTE, "outro.py"])
        self.assertEqual(ci_exigido.arquivos_de_teste_citados(None), [])


def pr_de_colaborador(**mudancas):
    from scripts.freios.test_registro_reconferido import CORPO, COLABORADOR, completo
    from scripts.freios.test_registro_estruturado import ARQUIVOS, comentario

    base = {
        "corpo": CORPO, "head": HEAD, "registros": [comentario(completo())], "arquivos": list(ARQUIVOS), "autor": COLABORADOR,
        "repositorio": REPO, "base": SAIDA, "commits": [CONSERTO, HEAD], **ci_verde(), "testes_lidos": dict(TESTE_LIDO),
    }
    return Pr(**{**base, **mudancas})


class NoCheckDaPr(unittest.TestCase):
    def falha(self, trecho, **mudancas):
        ok, mensagem = conferir(pr_de_colaborador(**mudancas))
        self.assertFalse(ok, mensagem)
        self.assertIn(trecho, mensagem)

    def test_tudo_certo_passa(self):
        ok, mensagem = conferir(pr_de_colaborador())
        self.assertTrue(ok, mensagem)

    def test_verificacao_vermelha_reprova(self):
        self.falha("terminou failure", corridas=troca(corridas_boas(), "Verificação (macos-latest)", conclusion="failure"))

    def test_verificacao_que_nao_rodou_reprova(self):
        self.falha("não rodou neste head", corridas=[c for c in corridas_boas() if c["name"] != "Verificação (ubuntu-latest)"])

    def test_verificacao_do_head_antigo_reprova(self):
        self.falha("não rodou neste head", corridas=corridas_boas(CONSERTO))

    def test_check_falso_de_outro_app_reprova(self):
        self.falha("não rodou neste head", corridas=[{**c, "app": {"id": 7}} for c in corridas_boas()])

    def test_qualidade_vermelha_reprova(self):
        self.falha(f'"{QUALIDADE}" terminou failure', corridas=troca(corridas_boas(), QUALIDADE, conclusion="failure"))

    def test_r15_nao_se_aplica_reprova_quando_a_verificacao_cobre(self):
        from scripts.freios.test_registro_estruturado import comentario, regra
        from scripts.freios.test_registro_reconferido import completo

        dados = regra(completo(), "R15", resposta="nao_se_aplica")
        self.falha("regra R15", registros=[comentario(dados)])

    def test_teste_citado_que_nao_existe_reprova(self):
        self.falha("não existe neste head", testes_lidos={TESTE: None})
        self.falha("não está em", testes_lidos={TESTE: "def test_outra_coisa(): pass"})

    def pr_da_casa(self, **mudancas):
        from scripts.freios.test_registro_da_pr import DONO, revisao

        base = {"corpo": "Atenção: BAIXA\nCategoria: freio\n" + FECHA, "head": HEAD, "registros": [revisao(HEAD)], "arquivos": BACKEND,
                "autor": DONO, "repositorio": REPO, **ci_verde()}
        return Pr(**{**base, **mudancas})

    def test_pr_da_casa_com_o_ci_verde_passa_sem_registro_estruturado(self):
        ok, mensagem = conferir(self.pr_da_casa())
        self.assertTrue(ok, mensagem)

    def test_pr_da_casa_tambem_precisa_do_ci_no_head(self):
        for mudancas in ({"corridas": [], "origens": {}}, {"corridas": troca(corridas_boas(), "Verificação (macos-latest)", conclusion="failure")},
                         {"origens": {}}):
            with self.subTest(mudancas=sorted(mudancas)):
                ok, mensagem = conferir(self.pr_da_casa(**mudancas))
                self.assertFalse(ok, mensagem)
                self.assertIn("check \"", mensagem)

    def test_pr_da_casa_so_de_documento_precisa_so_dos_basicos(self):
        basicos = [c for c in corridas_boas() if c["name"] in (QUALIDADE, TESTES_NA_BASE)]
        ok, mensagem = conferir(self.pr_da_casa(arquivos=["README.md"], corridas=basicos, origens=origens_de(basicos)))
        self.assertTrue(ok, mensagem)

    def test_o_dependabot_tambem_precisa_do_ci(self):
        ok, mensagem = conferir(self.pr_da_casa(autor="dependabot[bot]", arquivos=[".github/workflows/ci.yml"], corridas=[], origens={}))
        self.assertFalse(ok)
        self.assertIn(QUALIDADE, mensagem)

    def test_sem_registro_que_vale_nao_inventa_falta_de_teste(self):
        ok, mensagem = conferir(pr_de_colaborador(registros=[], testes_lidos={}))
        self.assertFalse(ok)
        self.assertNotIn("citado pelo mutante", mensagem)


if __name__ == "__main__":
    unittest.main()
