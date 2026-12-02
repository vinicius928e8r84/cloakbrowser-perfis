from __future__ import annotations

import json
import subprocess
import sys

import pytest

from .apoio_socio import ADMIN, CONTA, PASTA_DOS_SCRIPTS, SERVIDOR, Ambiente, arvore

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="os scripts do sócio são para o Mac")

ARGS = ("--servidor", SERVIDOR, "--conta", CONTA, "--administrador", ADMIN)
CASA_DO_MANAGER = ("Library", "Application Support", "CloakBrowser Manager")


def settings(ambiente):
    return ambiente.casa.joinpath(*CASA_DO_MANAGER, "settings.json")


def chamou(ambiente, programa):
    return [c for c in ambiente.chamadas() if c[0] == programa]


def test_caminho_normal_nao_cria_chave_e_roda_o_teste(tmp_path):
    ambiente = Ambiente(tmp_path)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS)

    assert feito.returncode == 0, feito.stdout + feito.stderr
    assert not (ambiente.casa / ".ssh").exists()
    assert "Sem chave para criar nem copiar" in feito.stdout
    assert "Resultado: 9 de 9 testes OK" in feito.stdout
    assert json.loads(settings(ambiente).read_text()) == {"servidor_endereco": SERVIDOR, "servidor_conta": CONTA}
    assert "DESLIGADO" in feito.stdout


def test_o_teste_do_caminho_normal_entra_no_sftp_sem_chave(tmp_path):
    ambiente = Ambiente(tmp_path)

    ambiente.rodar("configurar_socio.sh", *ARGS)

    sftp = chamou(ambiente, "sftp")[0]
    assert "PubkeyAuthentication=no" in sftp and "-i" not in sftp


def test_rodar_duas_vezes_nao_muda_nada_na_segunda(tmp_path):
    ambiente = Ambiente(tmp_path)
    ambiente.rodar("configurar_socio.sh", *ARGS)
    antes = settings(ambiente).read_text()

    feito = ambiente.rodar("configurar_socio.sh", *ARGS)

    assert feito.returncode == 0
    assert "Nada a mudar" in feito.stdout
    assert settings(ambiente).read_text() == antes


def test_configuracoes_que_o_manager_ja_tem_sao_preservadas(tmp_path):
    ambiente = Ambiente(tmp_path)
    settings(ambiente).parent.mkdir(parents=True)
    settings(ambiente).write_text(json.dumps({"licenca": "abc", "servidor_conta": "outra"}))

    ambiente.rodar("configurar_socio.sh", *ARGS, "--sem-teste")

    assert json.loads(settings(ambiente).read_text()) == {
        "licenca": "abc",
        "servidor_endereco": SERVIDOR,
        "servidor_conta": CONTA,
    }


def test_pasta_de_dados_escolhida_pelo_dono_do_mac_e_respeitada(tmp_path):
    ambiente = Ambiente(tmp_path)
    escolhida = tmp_path / "dados-escolhidos"
    apontador = ambiente.casa.joinpath(*CASA_DO_MANAGER, "pasta-de-dados.json")
    apontador.parent.mkdir(parents=True)
    apontador.write_text(json.dumps({"data_dir": str(escolhida)}))

    ambiente.rodar("configurar_socio.sh", *ARGS, "--sem-teste")

    assert json.loads((escolhida / "settings.json").read_text())["servidor_conta"] == CONTA
    assert not settings(ambiente).exists()


def test_manager_aberto_nao_e_tocado_e_mostra_o_que_digitar(tmp_path):
    ambiente = Ambiente(tmp_path)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--sem-teste", env={"CB_FAKE_MANAGER_ABERTO": "1"})

    assert feito.returncode == 0
    assert not settings(ambiente).exists()
    assert f"Endereço do servidor: {SERVIDOR}" in feito.stdout


def test_configuracoes_ilegiveis_nao_sao_sobrescritas(tmp_path):
    ambiente = Ambiente(tmp_path)
    settings(ambiente).parent.mkdir(parents=True)
    settings(ambiente).write_text("{quebrado")

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--sem-teste")

    assert settings(ambiente).read_text() == "{quebrado"
    assert "não mexi nele" in feito.stdout


def test_sem_teste_nao_chama_ssh_nem_sftp(tmp_path):
    ambiente = Ambiente(tmp_path)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--sem-teste")

    assert feito.returncode == 0
    assert chamou(ambiente, "ssh") == [] and chamou(ambiente, "sftp") == []


def test_plano_b_cria_so_uma_chave_sem_senha_e_o_bloco_do_ssh_config(tmp_path):
    ambiente = Ambiente(tmp_path, {"exige_chave": True})
    config = ambiente.casa / ".ssh" / "config"
    config.parent.mkdir(mode=0o755)
    config.write_text("Host outro\n    User fulano\n")

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b")

    chave = ambiente.casa / ".ssh" / "cloakbrowser_arquivos_ed25519"
    assert feito.returncode == 0, feito.stdout + feito.stderr
    assert sorted(item.name for item in (ambiente.casa / ".ssh").iterdir()) == [
        "cloakbrowser_arquivos_ed25519", "cloakbrowser_arquivos_ed25519.pub", "config"]
    assert (chave.stat().st_mode & 0o777) == 0o600
    assert (ambiente.casa / ".ssh").stat().st_mode & 0o777 == 0o700
    publica = chave.with_name(chave.name + ".pub").read_text().strip()
    assert publica in feito.stdout and publica.startswith("ssh-ed25519 ")
    assert "PRIVATE" not in feito.stdout
    texto = config.read_text()
    assert texto.startswith("Host outro\n    User fulano\n")
    assert f"Host {SERVIDOR}\n    User {CONTA}\n" in texto
    assert f"IdentityFile {chave}" in texto and "IdentitiesOnly yes" in texto
    assert (config.stat().st_mode & 0o777) == 0o600
    sftp = chamou(ambiente, "sftp")[0]
    assert "PubkeyAuthentication=no" not in sftp


def test_plano_b_repetido_reaproveita_a_chave_e_nao_duplica_o_bloco(tmp_path):
    ambiente = Ambiente(tmp_path)
    ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")
    chave = ambiente.casa / ".ssh" / "cloakbrowser_arquivos_ed25519"
    antes = chave.read_text()

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")

    assert "vou reaproveitar" in feito.stdout
    assert chave.read_text() == antes
    assert (ambiente.casa / ".ssh" / "config").read_text().count(f"Host {SERVIDOR}") == 1


def test_plano_b_repetido_deixa_o_ssh_config_igual_byte_a_byte(tmp_path):
    ambiente = Ambiente(tmp_path)
    config = ambiente.casa / ".ssh" / "config"
    config.parent.mkdir()
    config.write_text("Host outro\n    User fulano\n\n\n")
    ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")
    primeira = config.read_bytes()

    ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")
    ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")

    assert config.read_bytes() == primeira
    assert primeira.startswith(b"Host outro\n    User fulano\n\n# >>> ")


@pytest.mark.parametrize("quebrado", ["so_inicio", "so_fim", "inicio_duplo"])
def test_marcadores_fora_de_par_param_sem_mexer_no_ssh_config(tmp_path, quebrado):
    inicio = "# >>> cloakbrowser arquivos (gerado por configurar_socio.sh) >>>"
    fim = "# <<< cloakbrowser arquivos <<<"
    corpo = {
        "so_inicio": f"Host a\n{inicio}\nHost importante\n",
        "so_fim": f"Host a\n{fim}\nHost importante\n",
        "inicio_duplo": f"{inicio}\nHost a\n{inicio}\n{fim}\nHost importante\n",
    }[quebrado]
    ambiente = Ambiente(tmp_path)
    config = ambiente.casa / ".ssh" / "config"
    config.parent.mkdir()
    config.write_text(corpo)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")

    assert feito.returncode == 1
    assert config.read_text() == corpo
    assert "fora de par" in feito.stderr and "não mexi nele" in feito.stderr
    assert not (ambiente.casa / ".ssh" / "cloakbrowser_arquivos_ed25519").exists()


def test_o_bloco_do_plano_b_muda_se_o_servidor_mudar(tmp_path):
    ambiente = Ambiente(tmp_path)
    ambiente.rodar("configurar_socio.sh", *ARGS, "--plano-b", "--sem-teste")

    ambiente.rodar("configurar_socio.sh", "--servidor", "outro-servidor", "--conta", CONTA, "--plano-b", "--sem-teste")

    texto = (ambiente.casa / ".ssh" / "config").read_text()
    assert "Host outro-servidor" in texto and f"Host {SERVIDOR}" not in texto


def test_tailscale_fora_da_rede_pede_login_e_permitir_vpn_e_para(tmp_path):
    ambiente = Ambiente(tmp_path, estado="NeedsLogin")

    feito = ambiente.rodar("configurar_socio.sh", *ARGS)

    assert feito.returncode == 2
    assert "Permitir VPN" in feito.stdout and "Entrar (Log in)" in feito.stdout
    assert chamou(ambiente, "open") and chamou(ambiente, "ssh") == []
    assert not settings(ambiente).exists()


def test_sem_tailscale_baixa_confere_a_assinatura_instala_e_pede_o_login(tmp_path):
    ambiente = Ambiente(tmp_path, com_tailscale=False, estado="NeedsLogin")

    feito = ambiente.rodar("configurar_socio.sh", *ARGS)

    assert feito.returncode == 2, feito.stdout + feito.stderr
    assert "Tailscale instalado" in feito.stdout
    assert (ambiente.aplicativos / "Tailscale.app" / "Contents" / "MacOS" / "Tailscale").exists()
    assert chamou(ambiente, "curl")[0][1] == "https://pkgs.tailscale.com/stable/Tailscale-latest-macos.zip"
    assert "Permitir VPN" in feito.stdout
    assert arvore(ambiente.tmp) == []


@pytest.mark.parametrize(
    "env, trecho",
    [
        ({"CB_FAKE_EQUIPE": "AAAAAAAAAA"}, "não é assinado pela Tailscale"),
        ({"CB_FAKE_ASSINATURA_RUIM": "1"}, "assinatura do app baixado não confere"),
        ({"CB_FAKE_SEM_INTERNET": "1"}, "Não consegui baixar"),
    ],
)
def test_download_suspeito_ou_falho_nao_instala_nada(tmp_path, env, trecho):
    ambiente = Ambiente(tmp_path, com_tailscale=False)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS, env=env)

    assert feito.returncode == 1
    assert trecho in feito.stdout + feito.stderr
    assert list(ambiente.aplicativos.iterdir()) == []
    assert chamou(ambiente, "ssh") == []


def test_pasta_de_aplicativos_sem_permissao_para_e_explica(tmp_path):
    ambiente = Ambiente(tmp_path, com_tailscale=False)
    ambiente.aplicativos.chmod(0o555)

    feito = ambiente.rodar("configurar_socio.sh", *ARGS)

    ambiente.aplicativos.chmod(0o755)
    if feito.returncode == 1 and "não pode gravar" in feito.stderr:
        assert list(ambiente.aplicativos.iterdir()) == []
    else:
        pytest.skip("executando como usuário que ignora permissões")


def test_nunca_usa_sudo_nem_pede_senha(tmp_path):
    ambiente = Ambiente(tmp_path, com_tailscale=False)

    ambiente.rodar("configurar_socio.sh", *ARGS)

    programas = {c[0] for c in ambiente.chamadas()}
    assert "sudo" not in programas


def test_argumento_ruim_para_antes_de_mexer_em_qualquer_coisa(tmp_path):
    ambiente = Ambiente(tmp_path)

    feito = ambiente.rodar("configurar_socio.sh", "--servidor", "a b", "--conta", CONTA)

    assert feito.returncode == 64
    assert arvore(ambiente.casa) == []
    assert ambiente.chamadas() == []


def test_ajuda_funciona_sem_argumentos_de_servidor(tmp_path):
    feito = subprocess.run(
        ["/bin/bash", str(PASTA_DOS_SCRIPTS / "configurar_socio.sh"), "--help"],
        capture_output=True, text=True, check=False,
    )

    assert feito.returncode == 0
