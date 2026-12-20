import re
import unittest
from pathlib import Path

from scripts.freios.ci_de_teste import ci_verde
from scripts.freios.registro_da_pr import Pr, conferir
from scripts.freios.test_registro_da_pr import DONO, HEAD, REPO, revisao

RAIZ = Path(__file__).resolve().parents[2]
WORKFLOWS = RAIZ / ".github" / "workflows"
MODELO = RAIZ / ".github" / "PULL_REQUEST_TEMPLATE.md"
DOS_FREIOS = ("freios.yml", "registro-da-pr.yml")
DAS_PORTAS = (*DOS_FREIOS, "qualidade.yml")
USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)\s*$", re.M)


def ler(nome):
    return (WORKFLOWS / nome).read_text(encoding="utf-8")


class AsActionsEstaoFixadasPorSha(unittest.TestCase):
    def test_toda_action_de_todo_workflow_usa_sha_inteiro(self):
        arquivos = [WORKFLOWS / nome for nome in DAS_PORTAS]
        for arquivo in arquivos:
            usadas = USES.findall(arquivo.read_text(encoding="utf-8"))
            self.assertTrue(usadas, arquivo.name)
            for usada in usadas:
                with self.subTest(arquivo=arquivo.name, action=usada):
                    self.assertRegex(usada, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")

    def test_nenhum_checkout_deixa_o_token_no_git(self):
        for nome in DAS_PORTAS:
            texto = ler(nome)
            with self.subTest(arquivo=nome):
                self.assertEqual(texto.count("persist-credentials: false"), texto.count("actions/checkout@"))
                self.assertNotIn("git fetch", texto)

    def test_workflows_dos_freios_nao_tem_comentario(self):
        for arquivo in [WORKFLOWS / nome for nome in DAS_PORTAS]:
            with self.subTest(arquivo=arquivo.name):
                self.assertNotRegex(arquivo.read_text(encoding="utf-8"), r"(?m)^\s*#")

    def test_nenhum_roda_com_o_gatilho_que_entrega_segredo_ao_codigo_da_pr(self):
        for nome in DAS_PORTAS:
            with self.subTest(arquivo=nome):
                self.assertNotIn("pull_request_target", ler(nome))
                self.assertNotIn("workflow_run", ler(nome))
                self.assertNotIn("secrets.", ler(nome))

    def test_nenhum_passo_pode_falhar_e_deixar_o_job_verde(self):
        for nome in DAS_PORTAS:
            with self.subTest(arquivo=nome):
                self.assertNotIn("continue-on-error", ler(nome))


def passos(texto):
    return ["- " + pedaco for pedaco in texto.split("    steps:\n", 1)[1].split("      - ")[1:]]


def passo(texto, nome):
    achados = [p for p in passos(texto) if p.startswith(f"- name: {nome}\n")]
    if len(achados) != 1:
        raise AssertionError(f"esperava um passo {nome!r}, achei {len(achados)}")
    return achados[0]


class AsPortasSoValemContraAMain(unittest.TestCase):
    def test_o_primeiro_passo_reprova_pr_que_aponta_para_outro_ramo(self):
        for nome in DAS_PORTAS:
            with self.subTest(arquivo=nome):
                primeiro = passos(ler(nome))[0]
                self.assertTrue(primeiro.startswith("- name: A base é a main\n"), primeiro)
                self.assertIn("github.event.pull_request.base.ref != 'main'", primeiro)
                self.assertIn("exit 1", primeiro)

    def test_as_regras_vem_da_main_e_nunca_do_ramo_que_a_pr_escolheu(self):
        for nome in DAS_PORTAS:
            with self.subTest(arquivo=nome):
                self.assertNotIn("origin/$BASE", ler(nome))
                self.assertNotIn("base.ref }}", ler(nome))
                self.assertNotIn("git archive", ler(nome))


class WorkflowFreios(unittest.TestCase):
    def setUp(self):
        self.texto = ler("freios.yml")

    def test_nome_e_gatilhos(self):
        self.assertRegex(self.texto, r"(?m)^name: Freios$")
        self.assertIn("    name: Freios\n", self.texto)
        self.assertRegex(self.texto, r"(?m)^  pull_request:$")
        self.assertRegex(self.texto, r"(?m)^  push:\n    branches: \[main\]$")

    def test_dois_checkouts_os_freios_da_main_em_porta_e_a_pr_em_pr(self):
        self.assertEqual(self.texto.count("actions/checkout@"), 2)
        porta = passo(self.texto, "Freios da main em porta/")
        self.assertIn("ref: ${{ github.event_name == 'pull_request' && 'main' || github.sha }}\n", porta)
        self.assertIn("path: porta\n", porta)
        da_pr = passo(self.texto, "Arquivos conferidos em pr/")
        self.assertIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}\n", da_pr)
        self.assertIn("path: pr\n", da_pr)
        self.assertIn("fetch-depth: 0\n", da_pr)

    def test_os_freios_que_decidem_sao_os_da_main_isolados_dos_arquivos_da_pr(self):
        freios = passo(self.texto, "Freios")
        self.assertIn("working-directory: pr\n", freios)
        self.assertIn("python -I ../porta/scripts/freios/freios.py --tudo --sem-testes 2>&1 | tee", freios)
        self.assertIn('tee "$RUNNER_TEMP/freios.txt"', freios)
        self.assertIn("set -o pipefail", freios)
        self.assertNotIn("if:", freios)

    def test_as_ferramentas_dos_freios_que_decidem_sao_instaladas_da_main(self):
        instalar = passo(self.texto, "Instalar ruff e ESLint da main")
        self.assertIn("working-directory: porta\n", instalar)
        self.assertIn("python -m pip install --disable-pip-version-check -r scripts/freios/requirements.txt", instalar)
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund --prefix scripts/freios", instalar)

    def test_falha_se_alguma_ferramenta_for_pulada_com_o_codigo_da_main(self):
        pulo = passo(self.texto, "Nenhuma ferramenta pulada")
        self.assertIn("working-directory: porta\n", pulo)
        self.assertIn('python -E -s -m scripts.freios.sem_pulo "$RUNNER_TEMP/freios.txt"', pulo)

    def test_nenhum_codigo_da_pr_roda_antes_de_a_main_decidir(self):
        nomes = [p.split("\n", 1)[0] for p in passos(self.texto)]
        decide = nomes.index("- name: Testes dos freios da main")
        for p in passos(self.texto)[: decide + 1]:
            with self.subTest(passo=p.split("\n", 1)[0]):
                if "working-directory: pr\n" in p:
                    self.assertIn("python -I ../porta/", p)
                    self.assertNotIn("pip install", p)
                    self.assertNotIn("npm ", p)
        for p in passos(self.texto)[decide + 1:]:
            with self.subTest(passo=p.split("\n", 1)[0]):
                self.assertIn("github.event_name == 'pull_request'", p)
                self.assertIn("working-directory: pr\n", p)

    def test_a_pr_tambem_roda_os_freios_dela_nos_arquivos_dela(self):
        instalar = passo(self.texto, "Instalar ruff e ESLint da PR")
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund --prefix scripts/freios", instalar)
        da_pr = passo(self.texto, "Freios da PR nos arquivos dela")
        self.assertIn("python scripts/freios/freios.py --tudo --sem-testes 2>&1 | tee", da_pr)
        self.assertIn('tee "$RUNNER_TEMP/freios-da-pr.txt"', da_pr)
        self.assertIn("set -o pipefail", da_pr)
        pulo = passo(self.texto, "Nenhuma ferramenta pulada nos freios da PR")
        self.assertIn('python -m scripts.freios.sem_pulo "$RUNNER_TEMP/freios-da-pr.txt"', pulo)
        testes = passo(self.texto, "Testes dos freios da PR")
        self.assertIn("run: python -m unittest discover -s scripts/freios -t .\n", testes)

    def test_permissao_minima(self):
        self.assertRegex(self.texto, r"(?m)^permissions:\n  contents: read$")
        self.assertNotIn("write", self.texto)

    def test_entrega_o_ramo_e_o_autor_da_pr_aos_freios_de_autoria(self):
        self.assertIn("FREIOS_RAMO: ${{ github.head_ref }}", self.texto)
        self.assertIn("FREIOS_AUTOR_DA_PR: ${{ github.event.pull_request.user.login }}", self.texto)


class WorkflowRegistroDaPr(unittest.TestCase):
    def setUp(self):
        self.texto = ler("registro-da-pr.yml")

    def test_nome_do_job_e_gatilhos(self):
        self.assertRegex(self.texto, r"(?m)^name: Registro da PR$")
        self.assertIn("    name: Registro da PR\n", self.texto)
        self.assertRegex(self.texto, r"(?m)^  pull_request:$")
        self.assertRegex(self.texto, r"(?m)^  pull_request_review:$")

    def test_so_a_main_vai_para_o_disco(self):
        self.assertEqual(self.texto.count("actions/checkout@"), 1)
        checkout = passo(self.texto, "Regras da main, sem nenhum arquivo da PR")
        self.assertIn("ref: main\n", checkout)
        self.assertNotIn("path:", checkout)

    def test_roda_o_check_da_main_com_o_head_do_evento(self):
        registro = passo(self.texto, "Registro da PR")
        self.assertIn("run: python -E -s -m scripts.freios.registro_da_pr\n", registro)
        self.assertNotIn("working-directory", registro)
        self.assertIn("HEAD: ${{ github.event.pull_request.head.sha }}", registro)
        self.assertIn("PR: ${{ github.event.pull_request.number }}", registro)

    def test_so_le_a_pr(self):
        self.assertRegex(self.texto, r"(?m)^permissions:\n  contents: read\n  pull-requests: read$")


class WorkflowQualidade(unittest.TestCase):
    def setUp(self):
        self.texto = ler("qualidade.yml")

    def test_o_check_e_o_job_que_junta_as_medidas_e_os_testes_do_arnes(self):
        self.assertRegex(self.texto, r"(?m)^name: Qualidade dos testes$")
        self.assertEqual(self.texto.count("    name: Qualidade dos testes\n"), 1)
        junta = self.texto.split("  qualidade:\n", 1)[1]
        self.assertIn("    needs: [medida, arnes]\n", junta)
        self.assertIn("    if: ${{ always() }}\n", junta)
        self.assertIn('test "$MEDIDA" = "success"', junta)
        self.assertIn('test "$ARNES" = "success"', junta)
        self.assertIn("MEDIDA: ${{ needs.medida.result }}", junta)
        self.assertIn("ARNES: ${{ needs.arnes.result }}", junta)

    def test_so_roda_em_pr_e_com_permissao_minima(self):
        self.assertRegex(self.texto, r"(?m)^on:\n  pull_request:\n    types: \[opened, synchronize, reopened\]\n\npermissions:\n  contents: read$")
        self.assertNotIn("write", self.texto)

    def test_mede_o_backend_e_a_tela_e_uma_parte_nao_cancela_a_outra(self):
        self.assertIn("        parte: [backend, tela]\n", self.texto)
        self.assertIn("      fail-fast: false\n", self.texto)

    def test_o_arnes_que_mede_e_o_da_main_e_a_pr_fica_em_pr(self):
        porta = passo(self.texto, "Arnês da main em porta/")
        self.assertIn("ref: main\n", porta)
        self.assertIn("path: porta\n", porta)
        da_pr = passo(self.texto, "PR medida em pr/")
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}\n", da_pr)
        self.assertIn("path: pr\n", da_pr)
        medida = passo(self.texto, "Medida")
        self.assertIn("working-directory: porta\n", medida)
        self.assertIn('run: python -E -s -m scripts.porteiro.qualidade "$PARTE" --pr ../pr --saida "$RUNNER_TEMP/qualidade"\n', medida)
        self.assertIn("PARTE: ${{ matrix.parte }}", medida)
        self.assertNotIn("if:", medida)
        self.assertNotIn("||", medida)

    def test_as_ferramentas_do_arnes_vem_da_main_e_sao_instaladas_por_ultimo(self):
        nomes = [p.split("\n", 1)[0] for p in passos(self.texto)]
        do_backend = passo(self.texto, "Ferramentas do arnês da main para o backend")
        self.assertIn("working-directory: porta\n", do_backend)
        self.assertIn("python -m pip install --disable-pip-version-check -r scripts/porteiro/requirements.txt", do_backend)
        da_tela = passo(self.texto, "Ferramentas do arnês da main para a tela")
        self.assertIn("working-directory: porta\n", da_tela)
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund --legacy-peer-deps --prefix scripts/porteiro/stryker", da_tela)
        for da_pr, da_main in (("Dependências do backend da PR", "Ferramentas do arnês da main para o backend"), ("Dependências da tela da PR", "Ferramentas do arnês da main para a tela")):
            with self.subTest(passo=da_pr):
                self.assertLess(nomes.index(f"- name: {da_pr}"), nomes.index(f"- name: {da_main}"))
                self.assertLess(nomes.index(f"- name: {da_main}"), nomes.index("- name: Medida"))

    def test_o_que_roda_em_pr_so_instala_dependencias_sem_executar_codigo_da_pr(self):
        da_pr = [p for p in passos(self.texto) if "working-directory: pr" in p]
        self.assertEqual(len(da_pr), 2)
        for texto in da_pr:
            comandos = texto.split("run: ", 1)[1].replace("|\n", "").split("\n")
            for comando in (c.strip() for c in comandos if c.strip()):
                with self.subTest(comando=comando):
                    self.assertTrue(
                        comando.startswith(("python -m pip install --disable-pip-version-check -r backend/requirements.txt", "npm ci --ignore-scripts ")),
                        comando,
                    )

    def test_o_restic_do_backend_e_baixado_pelo_codigo_da_main(self):
        restic = passo(self.texto, "Restic do backend pelo código da main")
        self.assertIn("if: matrix.parte == 'backend'\n", restic)
        self.assertIn("working-directory: porta\n", restic)
        self.assertIn("run: python -E -s -m scripts.baixar_restic ../pr/build_restic\n", restic)

    def test_a_medida_so_roda_com_a_porta_intacta(self):
        nomes = [p.split("\n", 1)[0] for p in passos(self.texto)]
        guarda = passo(self.texto, "A porta continua como veio da main")
        self.assertIn("working-directory: porta\n", guarda)
        self.assertIn('run: test -z "$(git status --porcelain)"\n', guarda)
        self.assertNotIn("if:", guarda)
        for antes in ("Dependências do backend da PR", "Dependências da tela da PR", "Restic do backend pelo código da main",
                      "Ferramentas do arnês da main para o backend", "Ferramentas do arnês da main para a tela"):
            with self.subTest(passo=antes):
                self.assertLess(nomes.index(f"- name: {antes}"), nomes.index("- name: A porta continua como veio da main"))
        self.assertEqual(nomes.index("- name: A porta continua como veio da main") + 1, nomes.index("- name: Medida"))

    def test_o_relatorio_fica_guardado_mesmo_quando_a_medida_reprova(self):
        relatorio = passo(self.texto, "Relatório da medida")
        self.assertIn("if: ${{ !cancelled() }}\n", relatorio)
        self.assertIn("name: qualidade-${{ matrix.parte }}\n", relatorio)
        self.assertIn("path: ${{ runner.temp }}/qualidade\n", relatorio)

    def test_os_testes_do_arnes_da_pr_rodam_quando_a_pr_tem_o_arnes(self):
        testes = passo(self.texto, "Testes do arnês da PR")
        self.assertIn("if: hashFiles('scripts/porteiro/requirements.txt') != ''\n", testes)
        self.assertIn("run: python -m unittest discover -s scripts/porteiro -t .\n", testes)
        self.assertNotIn("working-directory", testes)


class ModeloDaPr(unittest.TestCase):
    def conferir(self, corpo):
        pr = Pr(corpo=corpo, head=HEAD, registros=[revisao(HEAD)], arquivos=["README.md"], autor=DONO, repositorio=REPO, **ci_verde())
        return conferir(pr)

    def preenchido(self, atencao, categoria="freio"):
        texto = MODELO.read_text(encoding="utf-8")
        texto = texto.replace("**Atenção:**", f"**Atenção:** {atencao}", 1)
        return texto.replace("**Categoria:**", f"**Categoria:** {categoria}", 1)

    def test_o_modelo_cru_nao_passa_e_o_que_esta_em_comentario_nao_conta(self):
        ok, mensagem = self.conferir(MODELO.read_text(encoding="utf-8"))
        self.assertFalse(ok)
        self.assertIn("não tem a linha de atenção", mensagem)
        self.assertIn("não tem a linha \"Categoria", mensagem)
        self.assertIn("não tem a URL completa da issue", mensagem)

    def test_o_modelo_preenchido_passa(self):
        texto = self.preenchido("BAIXA").replace("issues/N", "issues/3", 1)
        ok, mensagem = self.conferir(texto)
        self.assertTrue(ok, mensagem)

    def test_o_modelo_com_sem_issue_ou_parte_de_passa(self):
        texto = self.preenchido("MÉDIA", "conserto")
        antiga = "Closes https://github.com/vinicius928e8r84/cloakbrowser-perfis/issues/N"
        for linha in ("Sem issue", antiga.replace("Closes", "Parte de").replace("/N", "/4")):
            with self.subTest(linha=linha):
                ok, mensagem = self.conferir(texto.replace(antiga, linha, 1))
                self.assertTrue(ok, mensagem)

    def test_o_modelo_cita_os_dois_modulos_que_existem(self):
        texto = MODELO.read_text(encoding="utf-8")
        for modulo in ("registro_da_pr", "registrar_na_pr"):
            self.assertIn(modulo, texto)
            self.assertTrue((RAIZ / "scripts" / "freios" / f"{modulo}.py").is_file(), modulo)
        self.assertIn("python -m scripts.freios.registrar_na_pr", texto)


class DependabotDasAcoes(unittest.TestCase):
    def test_so_atualiza_github_actions(self):
        texto = (RAIZ / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'package-ecosystem: "([^"]+)"', texto), ["github-actions"])


if __name__ == "__main__":
    unittest.main()
