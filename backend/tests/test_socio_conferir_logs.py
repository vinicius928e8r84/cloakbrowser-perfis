from __future__ import annotations

import subprocess
import sys

import pytest

from .apoio_socio import BASH, CONTA, PASTA_DOS_SCRIPTS

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="o script do servidor roda no Linux")

SOCIO = "198.51.100.10"
DONO = "198.51.100.99"
SERVIDOR_IP = "198.51.100.20"
JANELA = ("2026-12-02T14:00:00Z", "2026-12-02T14:02:00Z")


def linha(hora: str, texto: str) -> str:
    return f"2026-12-02T{hora}+00:00 srv tailscaled[1]: {texto}"


def conexao(hora: str, sessao: str, usuario: str, origem: str = SOCIO) -> list[str]:
    return [
        linha(hora, f"ssh-conn-20261202T140000-ab12cd: handling conn: {origem}:5{sessao}->{usuario}@{SERVIDOR_IP}:22"),
        linha(hora, f'ssh-session({sessao}): handling new SSH connection from x@example.com ({origem}) to ssh-user "{usuario}"'),
    ]


def fim(hora: str, sessao: str, texto: str) -> str:
    return linha(hora, f"ssh-session({sessao}): {texto}")


def log_completo() -> list[str]:
    return [
        *conexao("14:00:10", "s1", CONTA),
        fim("14:00:12", "s1", "Session complete"),
        *conexao("14:00:20", "s2", CONTA),
        fim("14:00:21", "s2", "Wait: code=1"),
        *conexao("14:00:30", "s3", CONTA),
        fim("14:00:31", "s3", "Wait: code=1"),
        linha("14:00:40", f"ssh-conn-x: handling conn: {SOCIO}:5999->root@{SERVIDOR_IP}:22"),
        linha("14:00:50", f"ssh-conn-y: handling conn: {SOCIO}:5998->admin@{SERVIDOR_IP}:22"),
    ]


def rodar(tmp_path, linhas, *args, janela=JANELA):
    arquivo = tmp_path / "log.txt"
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return subprocess.run(
        [BASH, str(PASTA_DOS_SCRIPTS / "conferir_logs_servidor.sh"), "--de", janela[0], "--ate", janela[1],
         "--conta", CONTA, "--origem", SOCIO, "--arquivo", str(arquivo), *args],
        capture_output=True, text=True, timeout=60, check=False, env={"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp_path)},
    )


def tipos(saida: str) -> list[str]:
    return [item.split()[0] for item in saida.splitlines() if item.split() and item.split()[0] in ("OK", "FALHOU", "SEM", "INFO")]


def test_log_completo_confirma_as_recusas_na_janela(tmp_path):
    feito = rodar(tmp_path, log_completo())

    assert feito.returncode == 0, feito.stdout + feito.stderr
    assert tipos(feito.stdout) == ["OK", "OK", "OK", "INFO"]
    assert "2 sessões da conta saíram com erro" in feito.stdout


def test_terminal_que_rodou_aparece_como_sessao_sem_erro_a_mais(tmp_path):
    linhas = log_completo() + conexao("14:01:00", "s4", CONTA) + [fim("14:01:01", "s4", "Session complete")]

    feito = rodar(tmp_path, linhas)

    assert feito.returncode == 1
    assert "FALHOU" in tipos(feito.stdout)
    assert "2 sessões da conta terminaram sem erro" in feito.stdout


def test_administrador_aceito_reprova(tmp_path):
    linhas = log_completo() + conexao("14:01:00", "s5", "root")

    feito = rodar(tmp_path, linhas)

    assert feito.returncode == 1
    assert "alguém entrou como administrador" in feito.stdout


def test_so_conta_a_janela_e_a_origem_do_socio(tmp_path):
    fora = [
        linha("13:00:00", f"ssh-conn-z: handling conn: {SOCIO}:5001->root@{SERVIDOR_IP}:22"),
        *conexao("14:01:00", "s6", CONTA, origem=DONO),
        fim("14:01:01", "s6", "Session complete"),
    ]

    feito = rodar(tmp_path, log_completo() + fora)

    assert feito.returncode == 0, feito.stdout
    assert "1 tentativa(s)" not in feito.stdout
    assert "2 tentativa(s)" in feito.stdout


def test_sem_tentativa_do_administrador_no_log_pede_registro(tmp_path):
    linhas = [item for item in log_completo() if "root@" not in item and "admin@" not in item]

    feito = rodar(tmp_path, linhas)

    assert feito.returncode == 3
    assert "SEM" in tipos(feito.stdout)


def test_janela_sem_registro_falha(tmp_path):
    feito = rodar(tmp_path, log_completo(), janela=("2026-12-02T10:00:00Z", "2026-12-02T10:01:00Z"))

    assert feito.returncode == 1
    assert "nenhum registro na janela" in feito.stdout


def test_saida_nao_tem_conta_nem_endereco(tmp_path):
    feito = rodar(tmp_path, log_completo())

    for proibido in (CONTA, SOCIO, SERVIDOR_IP, "example.com"):
        assert proibido not in feito.stdout


def test_sshd_comum_nao_confirma_terminal_e_comando(tmp_path):
    linhas = [
        f"2026-12-02T14:00:10+00:00 srv sshd[9]: Accepted publickey for {CONTA} from {SOCIO} port 5000 ssh2: ED25519 SHA256:x",
        f"2026-12-02T14:00:40+00:00 srv sshd[9]: Failed publickey for root from {SOCIO} port 5001 ssh2",
    ]

    feito = rodar(tmp_path, linhas)

    assert feito.returncode == 3
    assert "sshd comum não registra" in feito.stdout


@pytest.mark.parametrize(
    "args, trecho",
    [
        (["--de", "ontem"], "Falta --de"),
        (["--de", JANELA[0], "--ate", JANELA[1], "--conta", "a b"], "conta"),
        (["--de", JANELA[0], "--ate", JANELA[1], "--conta", CONTA, "--unidade", "a;b"], "unidade"),
    ],
)
def test_argumento_ruim_para_com_uso(args, trecho):
    feito = subprocess.run(
        [BASH, str(PASTA_DOS_SCRIPTS / "conferir_logs_servidor.sh"), *args],
        capture_output=True, text=True, timeout=30, check=False, env={"PATH": "/usr/bin:/bin"},
    )

    assert feito.returncode == 64
    assert trecho in feito.stderr
