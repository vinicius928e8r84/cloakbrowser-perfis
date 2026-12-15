import json
import re
import unittest
from pathlib import Path

from scripts.freios.app_porta.configuracao import PERMISSOES_DO_APP

PASTA = Path(__file__).resolve().parent
GUIA = PASTA.parents[2] / "docs" / "porteiro-app-instalacao.md"


class Manifesto(unittest.TestCase):
    def setUp(self):
        self.manifesto = json.loads((PASTA / "manifesto.json").read_text(encoding="utf-8"))

    def test_permissoes_do_manifesto_sao_as_que_o_servico_confere(self):
        self.assertEqual(self.manifesto["default_permissions"], PERMISSOES_DO_APP)

    def test_so_o_minimo_e_nada_de_escrita_no_codigo(self):
        escritas = {nome for nome, nivel in self.manifesto["default_permissions"].items() if nivel != "read"}
        self.assertEqual(escritas, {"checks"})

    def test_sem_webhook_e_sem_eventos_e_privado(self):
        self.assertFalse(self.manifesto["hook_attributes"]["active"])
        self.assertEqual(self.manifesto["default_events"], [])
        self.assertFalse(self.manifesto["public"])


class Unidade(unittest.TestCase):
    def setUp(self):
        self.texto = (PASTA / "porteiro-app.service").read_text(encoding="utf-8")
        self.linhas = re.findall(r"^([A-Za-z]+)=(.*)$", self.texto, re.M)

    def valores(self, nome):
        return [valor for chave, valor in self.linhas if chave == nome]

    def test_roda_o_codigo_da_porta_e_le_a_configuracao_do_usuario_do_servico(self):
        self.assertEqual(self.valores("WorkingDirectory"), ["/var/lib/porteiro-app/porta"])
        self.assertIn("-m scripts.freios.app_porta rodar", self.texto)
        self.assertEqual(self.valores("Environment").count("PORTEIRO_APP_CONFIG=/etc/porteiro-app/config.json"), 1)

    def test_e_unidade_do_sistema_com_usuario_proprio_e_nao_do_usuario_do_dono(self):
        self.assertEqual(self.valores("User"), ["porteiro-app"])
        self.assertEqual(self.valores("Group"), ["porteiro-app"])
        self.assertEqual(self.valores("WantedBy"), ["multi-user.target"])
        self.assertNotIn("%h", self.texto)
        self.assertNotIn("default.target", self.texto)

    def test_so_a_pasta_de_estado_e_gravavel_e_a_casa_dos_usuarios_nao_aparece(self):
        self.assertEqual(self.valores("ProtectSystem"), ["strict"])
        self.assertEqual(self.valores("ProtectHome"), ["yes"])
        self.assertEqual(self.valores("ReadWritePaths"), [])
        self.assertEqual(self.valores("StateDirectory"), ["porteiro-app"])
        self.assertEqual(self.valores("StateDirectoryMode"), ["0700"])
        self.assertEqual(self.valores("ConfigurationDirectoryMode"), ["0700"])
        self.assertEqual(self.valores("PrivateTmp"), ["yes"])
        self.assertEqual(self.valores("ReadOnlyPaths"), ["/etc/porteiro-app /run"])
        self.assertEqual(self.valores("TemporaryFileSystem"), ["/dev/shm"])
        self.assertEqual(self.valores("PrivateIPC"), ["yes"])

    def test_o_run_do_host_e_somente_leitura_e_a_fila_de_mensagens_e_privada(self):
        self.assertIn("/run", self.valores("ReadOnlyPaths")[0].split())
        self.assertEqual(self.valores("PrivateIPC"), ["yes"])
        self.assertNotIn("/run", " ".join(self.valores("ReadWritePaths")).split())

    def test_o_que_o_servico_cria_nasce_so_do_dono_e_nao_ganha_privilegio(self):
        self.assertEqual(self.valores("UMask"), ["0077"])
        self.assertEqual(self.valores("NoNewPrivileges"), ["yes"])
        self.assertEqual(self.valores("CapabilityBoundingSet"), [""])
        self.assertEqual(self.valores("AmbientCapabilities"), [""])

    def test_fecha_o_que_o_servico_nao_usa(self):
        for nome in (
            "PrivateDevices", "PrivateUsers", "ProtectKernelTunables", "ProtectKernelModules", "ProtectKernelLogs",
            "ProtectControlGroups", "ProtectClock", "ProtectHostname", "RestrictNamespaces", "RestrictRealtime",
            "RestrictSUIDSGID", "LockPersonality", "RemoveIPC",
        ):
            self.assertEqual(self.valores(nome), ["yes"], nome)
        self.assertEqual(self.valores("ProtectProc"), ["invisible"])
        self.assertEqual(self.valores("ProcSubset"), ["pid"])
        self.assertEqual(self.valores("KeyringMode"), ["private"])
        self.assertEqual(self.valores("SystemCallArchitectures"), ["native"])
        self.assertEqual(self.valores("SystemCallFilter"), ["@system-service", "~@privileged @resources"])
        self.assertEqual(self.valores("RestrictAddressFamilies"), ["AF_INET AF_INET6 AF_UNIX"])
        self.assertEqual(self.valores("MemoryMax"), ["2G"])
        self.assertEqual(self.valores("TasksMax"), ["512"])

    def test_nao_prende_a_memoria_porque_o_node_do_eslint_precisa_de_memoria_executavel(self):
        self.assertEqual(self.valores("MemoryDenyWriteExecute"), [])

    def test_reinicia_para_pegar_a_versao_nova_mas_nao_insiste_em_configuracao_errada(self):
        self.assertIn("Restart=always", self.texto)
        self.assertIn("RestartPreventExitStatus=78", self.texto)

    def test_nao_carrega_nenhum_segredo(self):
        self.assertNotRegex(self.texto, r"(?i)token|private key|ghs_|ghp_")


class Guia(unittest.TestCase):
    def setUp(self):
        self.guia = GUIA.read_text(encoding="utf-8")
        self.unidade = (PASTA / "porteiro-app.service").read_text(encoding="utf-8")

    def test_guia_instala_a_unit_do_sistema_com_o_usuario_e_as_pastas_da_unit(self):
        for trecho in ("useradd --system", "porteiro-app", "/etc/porteiro-app/chave.pem", "/var/lib/porteiro-app", "/etc/systemd/system/porteiro-app.service"):
            self.assertIn(trecho, self.guia)
        self.assertNotIn("systemctl --user enable", self.guia)
        self.assertNotIn("~/reservas-privadas", self.guia)

    def test_guia_manda_provar_o_efeito_do_isolamento_e_nao_so_a_nota(self):
        self.assertIn("systemd-analyze security", self.guia)
        self.assertIn("systemd-run --wait --pipe", self.guia)
        self.assertIn("NEGADO", self.guia)

    def test_a_sonda_do_guia_tenta_escrever_no_run_e_na_fila_de_mensagens_do_host(self):
        for trecho in ("touch /run/lock/prova", "touch /run/screen/prova", "touch /run/cloud-init/tmp/prova", "fila_do_servico=$(stat -c %D /dev/mqueue)", "fila_do_host=$(stat -c %D /dev/mqueue)"):
            self.assertIn(trecho, self.guia)

    def test_guia_nao_promete_que_o_verde_antigo_cai_com_o_servico_parado(self):
        self.assertNotIn("as PRs ficam sem os checks e **não mesclam**", self.guia)
        self.assertIn("continua verde até o serviço voltar", self.guia)

    def test_a_prova_do_guia_copia_as_propriedades_de_isolamento_da_unit(self):
        copiadas = self.guia.split("grep -E '^(")[1].split(")")[0].split("|")
        diretivas = set(re.findall(r"^([A-Za-z]+)=", self.unidade, re.M))
        for nome in ("ProtectHome", "ProtectSystem", "PrivateTmp", "UMask", "StateDirectory", "SystemCallFilter", "RestrictNamespaces"):
            self.assertTrue(any(nome.startswith(prefixo) for prefixo in copiadas), nome)
            self.assertIn(nome, diretivas)


if __name__ == "__main__":
    unittest.main()
