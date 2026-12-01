import subprocess
from pathlib import Path

import pytest

from backend.servidor_transporte import ErroDeTransporte, TransporteSftp


class SftpDeMentira:
    def __init__(self, *respostas: tuple[int, str]):
        self.respostas = list(respostas)
        self.chamadas: list[tuple[list[str], str]] = []

    def __call__(self, comando, input="", **_):
        self.chamadas.append((comando, input))
        codigo, erro = self.respostas.pop(0) if self.respostas else (0, "")
        return subprocess.CompletedProcess(comando, codigo, stdout="", stderr=erro)


def transporte(sftp, tmp_path: Path) -> TransporteSftp:
    return TransporteSftp("servidor-de-teste", "conta-de-teste", tmp_path / "known_hosts", executar=sftp)


def test_o_sftp_so_confia_na_chave_do_known_hosts_do_manager(tmp_path: Path):
    sftp = SftpDeMentira()

    transporte(sftp, tmp_path).testar()

    comando, entrada = sftp.chamadas[0]
    assert comando[0] == "sftp"
    assert "StrictHostKeyChecking=yes" in comando
    assert f"UserKnownHostsFile={tmp_path / 'known_hosts'}" in comando
    assert "BatchMode=yes" in comando
    assert comando[-1] == "conta-de-teste@servidor-de-teste"
    assert entrada == "pwd\n"


def test_criar_a_pasta_da_trava_cria_os_pais_e_depois_a_pasta(tmp_path: Path):
    sftp = SftpDeMentira()

    assert transporte(sftp, tmp_path).criar_pasta("perfis/abc/trava") is True

    assert sftp.chamadas[0][1].splitlines() == [
        "-mkdir cloakbrowser",
        "-mkdir cloakbrowser/perfis",
        "-mkdir cloakbrowser/perfis/abc",
        "mkdir cloakbrowser/perfis/abc/trava",
    ]


def test_pasta_que_ja_existe_nao_e_erro_e_diz_que_nao_criou(tmp_path: Path):
    sftp = SftpDeMentira((1, "Couldn't create directory: Failure"), (0, ""))

    assert transporte(sftp, tmp_path).criar_pasta("perfis/abc/trava") is False


def test_falha_que_nao_e_pasta_existente_vira_erro_de_transporte(tmp_path: Path):
    sftp = SftpDeMentira((255, "Connection timed out"), (1, "not found"))

    with pytest.raises(ErroDeTransporte, match="timed out"):
        transporte(sftp, tmp_path).criar_pasta("perfis/abc/trava")


def test_o_restic_usa_o_mesmo_ssh_travado_e_o_caminho_do_servidor(tmp_path: Path):
    alvo = transporte(SftpDeMentira(), tmp_path)

    opcoes = alvo.opcoes_restic()

    assert alvo.repositorio_restic("perfis/abc/restic") == (
        "sftp:conta-de-teste@servidor-de-teste:cloakbrowser/perfis/abc/restic"
    )
    assert opcoes[0] == "-o"
    assert opcoes[1].startswith("sftp.command=ssh ")
    assert "StrictHostKeyChecking=yes" in opcoes[1]
    assert opcoes[1].endswith("conta-de-teste@servidor-de-teste -s sftp")


@pytest.mark.parametrize("caminho", ["../fora", "perfis/../../fora", "/absoluto", "com espaço", "a;b"])
def test_caminho_estranho_e_recusado(tmp_path: Path, caminho: str):
    with pytest.raises(ErroDeTransporte):
        transporte(SftpDeMentira(), tmp_path).criar_pasta(caminho)
