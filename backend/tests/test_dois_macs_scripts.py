from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="os scripts do teste dos dois Macs rodam na VPS e no Mac")

PASTA = Path(__file__).resolve().parents[2] / "scripts" / "dois_macs"
CORPO = "AAAAC3NzaC1lZDI1NTE5AAAAIExemploDeChavePublicaSoParaTeste0000000"
IP = "192.0.2.10"

SSH_FALSO = """#!/bin/bash
comando=
while [ $# -gt 0 ]; do
    case "$1" in
        -F|-i|-o) shift 2 ;;
        -W) printf '%s\n' "-W $2" >> "$CB_LOG"; exit "${CB_W:-1}" ;;
        -R) printf '%s\n' "-R $2" >> "$CB_LOG"; exit "${CB_R:-255}" ;;
        *@*) shift; comando="$*"; break ;;
        *) shift ;;
    esac
done
printf '%s\n' "$comando" >> "$CB_LOG"
if [ -f "$HOME/.ssh/authorized_keys" ] && ! grep -q "$CB_CORPO" "$HOME/.ssh/authorized_keys"; then
    echo "Permission denied (publickey)." >&2
    exit 255
fi
bash -c "$comando"
"""


def rodar(tmp_path, *args, **extra):
    casa = tmp_path / "casa"
    casa.mkdir(exist_ok=True)
    chave = tmp_path / "chave"
    chave.write_text("privada\n")
    (tmp_path / "chave.pub").write_text(f"ssh-ed25519 {CORPO} factory@vps\n")
    falso = tmp_path / "ssh"
    falso.write_text(SSH_FALSO)
    falso.chmod(falso.stat().st_mode | stat.S_IXUSR)
    ambiente = {
        **os.environ,
        "HOME": str(casa),
        "CB_CHAVE_DO_TESTE": str(chave),
        "CB_SSH": str(falso),
        "CB_LOG": str(tmp_path / "log"),
        "CB_CORPO": CORPO,
        **extra,
    }
    return subprocess.run(
        ["bash", str(PASTA / "chave_do_socio.sh"), *args], capture_output=True, text=True, env=ambiente
    )


def colar(tmp_path, comando):
    return subprocess.run(["bash", "-c", comando], capture_output=True, text=True, env={**os.environ, "HOME": str(tmp_path / "casa")})


def test_o_comando_do_socio_poe_a_chave_uma_vez_com_from(tmp_path):
    feito = rodar(tmp_path, "comando", "--ip-da-vps", IP)
    assert feito.returncode == 0, feito.stderr
    comando = feito.stdout.strip()
    assert comando.count("\n") == 0

    for _ in range(2):
        colado = colar(tmp_path, comando)
        assert colado.returncode == 0, colado.stderr
        assert "Pronto: a chave do teste está no usuário" in colado.stdout

    autorizadas = tmp_path / "casa" / ".ssh" / "authorized_keys"
    assert autorizadas.read_text().splitlines() == [
        f'from="{IP}",restrict,port-forwarding,permitopen="127.0.0.1:8080",permitlisten="127.0.0.1:1" ssh-ed25519 {CORPO} cb-teste-dois-macs'
    ]
    assert stat.S_IMODE(autorizadas.stat().st_mode) == 0o600
    assert stat.S_IMODE(autorizadas.parent.stat().st_mode) == 0o700


def test_o_comando_preserva_as_outras_chaves(tmp_path):
    ssh = tmp_path / "casa" / ".ssh"
    ssh.mkdir(parents=True)
    (ssh / "authorized_keys").write_text("ssh-ed25519 OUTRA dono@pc\n")

    colar(tmp_path, rodar(tmp_path, "comando", "--ip-da-vps", IP).stdout)

    linhas = (ssh / "authorized_keys").read_text().splitlines()
    assert linhas[0] == "ssh-ed25519 OUTRA dono@pc" and linhas[1].endswith("cb-teste-dois-macs")


@pytest.mark.parametrize("ip", ["192.0.2", "", "192.0.2.1;rm", "exemplo"])
def test_o_comando_recusa_ip_fora_da_rede_privada(tmp_path, ip):
    feito = rodar(tmp_path, "comando", "--ip-da-vps", ip)

    assert feito.returncode == 64 and "IPv4" in feito.stderr


def test_o_comando_recusa_chave_que_nao_e_ed25519(tmp_path):
    rodar(tmp_path, "--help")
    (tmp_path / "chave.pub").write_text("ssh-rsa AAAA factory@vps\n")
    ambiente = {**os.environ, "CB_CHAVE_DO_TESTE": str(tmp_path / "chave")}

    feito = subprocess.run(
        ["bash", str(PASTA / "chave_do_socio.sh"), "comando", "--ip-da-vps", IP], capture_output=True, text=True, env=ambiente
    )

    assert feito.returncode == 64 and "ssh-ed25519" in feito.stderr


def test_conferir_e_tirar(tmp_path):
    colar(tmp_path, rodar(tmp_path, "comando", "--ip-da-vps", IP).stdout)
    autorizadas = tmp_path / "casa" / ".ssh" / "authorized_keys"
    autorizadas.write_text("ssh-ed25519 OUTRA dono@pc\n" + autorizadas.read_text())

    conferido = rodar(tmp_path, "conferir", "--alvo", "teste@192.0.2.30")
    assert conferido.returncode == 0, conferido.stderr
    assert "-W 127.0.0.1:22" in (tmp_path / "log").read_text()
    assert "-R 127.0.0.1:47999:127.0.0.1:22" in (tmp_path / "log").read_text()
    assert "recusa o repasse reverso" in conferido.stdout

    tirado = rodar(tmp_path, "tirar", "--alvo", "teste@192.0.2.30")
    assert tirado.returncode == 0, tirado.stderr
    assert "não entra mais" in tirado.stdout
    assert autorizadas.read_text() == "ssh-ed25519 OUTRA dono@pc\n"


def test_conferir_falha_se_a_chave_repassa_outra_porta(tmp_path):
    colar(tmp_path, rodar(tmp_path, "comando", "--ip-da-vps", IP).stdout)

    feito = rodar(tmp_path, "conferir", "--alvo", "teste@192.0.2.30", CB_W="0")

    assert feito.returncode == 1 and "repassou a porta 22" in feito.stderr


def test_conferir_falha_se_a_chave_aceita_repasse_reverso(tmp_path):
    colar(tmp_path, rodar(tmp_path, "comando", "--ip-da-vps", IP).stdout)

    feito = rodar(tmp_path, "conferir", "--alvo", "teste@192.0.2.30", CB_R="0")

    assert feito.returncode == 1 and "repasse reverso" in feito.stderr


@pytest.mark.parametrize("alvo", ["sem-arroba", "teste@", "a b@192.0.2.1", "teste@192.0.2.1;id"])
def test_alvo_invalido_para(tmp_path, alvo):
    feito = rodar(tmp_path, "tirar", "--alvo", alvo)

    assert feito.returncode == 64 and "usuario@endereco" in feito.stderr


def test_servidor_dos_perfis_pede_root_e_tem_ajuda():
    ajuda = subprocess.run(["bash", str(PASTA / "servidor_perfis.sh"), "--help"], capture_output=True, text=True)
    assert ajuda.returncode == 0 and "tailscaled" in ajuda.stdout

    desconhecida = subprocess.run(["bash", str(PASTA / "servidor_perfis.sh"), "--qualquer"], capture_output=True, text=True)
    assert desconhecida.returncode == 64 and "Opção desconhecida" in desconhecida.stderr

    if os.geteuid() != 0:
        sem_root = subprocess.run(["bash", str(PASTA / "servidor_perfis.sh")], capture_output=True, text=True)
        assert sem_root.returncode == 64 and "root" in sem_root.stderr
