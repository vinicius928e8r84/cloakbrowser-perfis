from __future__ import annotations

import socket
import sys

import pytest

from .apoio_socio import (
    ADMIN,
    CONTA,
    PASTA_DOS_SCRIPTS,
    SERVIDOR,
    STATUS_COM_OUTRO_APARELHO,
    STATUS_SO_O_SERVIDOR,
    Ambiente,
    arvore,
)

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="os scripts do sócio são para o Mac")

ARGS = ("--servidor", SERVIDOR, "--conta", CONTA, "--administrador", ADMIN)


def linhas_de_teste(saida: str) -> list[str]:
    inicio = saida.index("===== RESUMO")
    return [linha for linha in saida[inicio:].splitlines() if linha.startswith(("OK ", "FALHOU"))]


def linha_de(saida: str, trecho: str) -> str:
    achadas = [linha for linha in linhas_de_teste(saida) if trecho in linha]
    assert len(achadas) == 1, achadas
    return achadas[0]


@pytest.fixture
def ambiente(tmp_path):
    return Ambiente(tmp_path)


def test_tudo_certo_imprime_uma_linha_por_teste_e_sai_com_zero(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 0, feito.stdout + feito.stderr
    linhas = linhas_de_teste(feito.stdout)
    assert len(linhas) == 9
    assert all(linha.startswith("OK ") for linha in linhas)
    assert "Resultado: 9 de 9 testes OK" in feito.stdout
    assert "janela (UTC): " in feito.stdout


def test_o_resumo_nao_tem_servidor_conta_endereco_nem_email(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    resumo = feito.stdout[feito.stdout.index("===== RESUMO"):]
    for proibido in (SERVIDOR, CONTA, ADMIN, "192.0.2.7", "198.51.100", "@"):
        assert proibido not in resumo


def test_o_sftp_entra_sem_chave_nenhuma(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 0
    sftp = next(c for c in ambiente.chamadas() if c[0] == "sftp")
    assert "PubkeyAuthentication=no" in sftp
    assert "-F" in sftp and "/dev/null" in sftp
    assert "-i" not in sftp
    assert "2 itens na pasta" in linha_de(feito.stdout, "SFTP")


def test_servidor_que_exige_chave_reprova_o_sftp_com_a_causa_sem_nomes(tmp_path):
    ambiente = Ambiente(tmp_path, {"exige_chave": True})

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 1
    linha = linha_de(feito.stdout, "SFTP")
    assert linha.startswith("FALHOU")
    assert "Permission denied" in linha
    assert CONTA not in linha and SERVIDOR not in linha


def test_plano_b_deixa_a_chave_do_usuario_valer(tmp_path):
    ambiente = Ambiente(tmp_path, {"exige_chave": True})

    feito = ambiente.rodar("testar_acesso.sh", *ARGS, "--plano-b")

    assert feito.returncode == 0, feito.stdout
    sftp = next(c for c in ambiente.chamadas() if c[0] == "sftp")
    assert "PubkeyAuthentication=no" not in sftp


@pytest.mark.parametrize(
    "cenario, trecho",
    [
        ({"terminal": "abre"}, "terminal"),
        ({"comando": "roda"}, "comando remoto"),
        ({"L": "aceita"}, "-L"),
        ({"L": "aceita_sem_destino"}, "-L"),
        ({"R": "aceita"}, "-R"),
        ({"admin": "aceita"}, "administrador (root)"),
    ],
)
def test_o_que_deveria_ser_recusado_e_aceito_reprova_so_aquele_teste(tmp_path, cenario, trecho):
    ambiente = Ambiente(tmp_path, cenario)

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 1
    assert linha_de(feito.stdout, trecho).startswith("FALHOU")
    reprovadas = [linha for linha in linhas_de_teste(feito.stdout) if linha.startswith("FALHOU")]
    assert len(reprovadas) == (2 if trecho == "administrador (root)" else 1)


def test_administrador_informado_e_testado_alem_do_root(tmp_path):
    ambiente = Ambiente(tmp_path)

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert linha_de(feito.stdout, "administrador (root)").startswith("OK")
    assert linha_de(feito.stdout, "administrador (conta informada)").startswith("OK")
    usuarios = [c[-2].split("@")[0] for c in ambiente.chamadas() if c[0] == "ssh" and "@" in c[-2]]
    assert ADMIN in usuarios and "root" in usuarios


def test_sem_administrador_informado_testa_so_o_root_e_avisa(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", "--servidor", SERVIDOR, "--conta", CONTA)

    assert feito.returncode == 0
    assert len(linhas_de_teste(feito.stdout)) == 8
    assert "não foi informada" in feito.stdout


def test_o_repasse_local_recusado_so_conta_quando_o_servidor_fecha_a_conexao(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert "fechou a conexão repassada" in linha_de(feito.stdout, "-L")


def test_sem_rede_todo_teste_falha_e_diz_que_nao_provou_nada(tmp_path):
    ambiente = Ambiente(tmp_path, {"rede": True})

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 1
    linhas = linhas_de_teste(feito.stdout)
    boas = [linha for linha in linhas if linha.startswith("OK ")]
    assert len(boas) == 1 and "tailscale status" in boas[0]
    assert "sem conexão" in linha_de(feito.stdout, "terminal")
    assert [c[0] for c in ambiente.chamadas()] == ["sftp"]


def test_outro_aparelho_do_dono_no_status_reprova(tmp_path):
    ambiente = Ambiente(tmp_path, status=STATUS_COM_OUTRO_APARELHO)

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    linha = linha_de(feito.stdout, "tailscale status")
    assert linha.startswith("FALHOU")
    assert "1 aparelho(s)" in linha
    assert "notebook-do-dono" not in feito.stdout


def test_status_com_o_servidor_pelo_nome_completo_ou_pelo_ip_passa(ambiente):
    completo = f"{SERVIDOR}.exemplo.ts.net"

    feito = ambiente.rodar("testar_acesso.sh", "--servidor", completo, "--conta", CONTA)
    por_ip = ambiente.rodar("testar_acesso.sh", "--servidor", "198.51.100.20", "--conta", CONTA)

    assert linha_de(feito.stdout, "tailscale status").startswith("OK")
    assert linha_de(por_ip.stdout, "tailscale status").startswith("OK")


def test_servidor_e_conta_podem_vir_por_variavel(ambiente):
    feito = ambiente.rodar(
        "testar_acesso.sh", env={"CB_SERVIDOR": SERVIDOR, "CB_CONTA": CONTA, "CB_ADMIN": ADMIN}
    )

    assert feito.returncode == 0, feito.stdout + feito.stderr
    assert len(linhas_de_teste(feito.stdout)) == 9


@pytest.mark.parametrize(
    "args, trecho",
    [
        ((), "Falta o nome do servidor"),
        (("--servidor", SERVIDOR), "Falta a conta"),
        (("--servidor", "-oProxyCommand=x", "--conta", CONTA), "caracteres"),
        (("--servidor", SERVIDOR, "--conta", "a b"), "caracteres"),
        (("--servidor", SERVIDOR, "--conta", CONTA, "--administrador", "a;b"), "caracteres"),
        (("--servidor", SERVIDOR, "--conta", CONTA, "--zzz"), "Opção desconhecida"),
    ],
)
def test_argumento_ruim_para_antes_de_tocar_na_rede(ambiente, args, trecho):
    feito = ambiente.rodar("testar_acesso.sh", *args)

    assert feito.returncode == 64
    assert trecho in feito.stderr
    assert ambiente.chamadas() == []


def test_nao_grava_nada_no_mac_alem_da_pasta_temporaria_que_some(ambiente):
    antes = arvore(ambiente.casa)

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert feito.returncode == 0
    assert arvore(ambiente.casa) == antes
    assert arvore(ambiente.tmp) == []
    ssh = [c for c in ambiente.chamadas() if c[0] == "ssh"]
    assert ssh and all(f"UserKnownHostsFile={ambiente.tmp}" in " ".join(c) for c in ssh)


def test_pasta_temporaria_some_tambem_quando_um_teste_reprova(tmp_path):
    ambiente = Ambiente(tmp_path, {"L": "aceita", "R": "aceita"})

    ambiente.rodar("testar_acesso.sh", *ARGS)

    assert arvore(ambiente.tmp) == []


def test_os_scripts_nao_pedem_senha_de_administrador():
    for script in PASTA_DOS_SCRIPTS.glob("*.sh"):
        texto = script.read_text(encoding="utf-8")
        assert "sudo" not in texto
        assert SERVIDOR not in texto and CONTA not in texto


def test_outras_portas_fechadas_passam_e_dizem_quantas_tentou(ambiente):
    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert "nenhuma de 6 portas conectou" in linha_de(feito.stdout, "outras portas")


def test_outra_porta_aberta_no_servidor_reprova_so_esse_teste(tmp_path):
    ambiente = Ambiente(tmp_path, status=STATUS_SO_O_SERVIDOR.replace("198.51.100.20", "127.0.0.1"))
    escuta = socket.socket()
    escuta.bind(("127.0.0.1", 0))
    escuta.listen(5)
    aberta = escuta.getsockname()[1]
    fechada = socket.socket()
    fechada.bind(("127.0.0.1", 0))
    livre = fechada.getsockname()[1]
    fechada.close()
    try:
        feito = ambiente.rodar(
            "testar_acesso.sh", "--servidor", "127.0.0.1", "--conta", CONTA,
            env={"CB_OUTRAS_PORTAS": f"{livre} {aberta}"},
        )
    finally:
        escuta.close()

    assert feito.returncode == 1
    linha = linha_de(feito.stdout, "outras portas")
    assert linha.startswith("FALHOU") and linha.endswith(f"(aberta(s): {aberta})")
    reprovadas = [linha for linha in linhas_de_teste(feito.stdout) if linha.startswith("FALHOU")]
    assert len(reprovadas) == 1


def test_sem_rede_o_teste_das_outras_portas_nao_passa(tmp_path):
    ambiente = Ambiente(tmp_path, {"rede": True})

    feito = ambiente.rodar("testar_acesso.sh", *ARGS)

    assert "sem conexão" in linha_de(feito.stdout, "outras portas")
