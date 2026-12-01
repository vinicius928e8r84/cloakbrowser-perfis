import subprocess
from pathlib import Path

import pytest

from backend.servidor_transporte import ErroDeTransporte, TransporteLocal, TransporteSftp


class SftpComSaida:
    def __init__(self, *respostas: tuple[int, str, str]):
        self.respostas = list(respostas)
        self.entradas: list[str] = []

    def __call__(self, comando, input="", **_):
        self.entradas.append(input)
        codigo, saida, erro = self.respostas.pop(0) if self.respostas else (0, "", "")
        return subprocess.CompletedProcess(comando, codigo, stdout=saida, stderr=erro)


def sftp(tmp_path: Path, executar) -> TransporteSftp:
    return TransporteSftp("servidor-de-teste", "conta-de-teste", tmp_path / "known_hosts", executar=executar)


def test_listar_devolve_so_os_nomes_e_ignora_o_eco_do_sftp(tmp_path: Path):
    saida = (
        "sftp> ls -1 cloakbrowser/comum/macs\n"
        "cloakbrowser/comum/macs/b.json\n"
        "cloakbrowser/comum/macs/a.json\n"
        "\n"
    )
    falso = SftpComSaida((0, saida, ""))

    assert sftp(tmp_path, falso).listar("comum/macs") == ["a.json", "b.json"]
    assert falso.entradas == ["ls -1 cloakbrowser/comum/macs\n"]


def test_listar_pasta_que_nao_existe_devolve_lista_vazia(tmp_path: Path):
    falso = SftpComSaida((1, "", "not found"), (0, "", ""), (1, "", "not found"))

    assert sftp(tmp_path, falso).listar("comum/macs") == []


def test_listar_com_o_servidor_fora_do_ar_vira_erro_de_transporte(tmp_path: Path):
    sem_nome = "ssh: Could not resolve hostname servidor-que-nao-existe.invalid"
    falso = SftpComSaida(*[(255, "", sem_nome)] * 3)

    with pytest.raises(ErroDeTransporte, match="Could not resolve hostname"):
        sftp(tmp_path, falso).listar("comum/macs")


def test_uso_do_disco_vem_do_df_do_sftp(tmp_path: Path):
    saida = "sftp> df cloakbrowser\n    Size     Used    Avail   (root)    %Capacity\n 1000 850 150 150 85%\n"
    falso = SftpComSaida((0, saida, ""))

    assert sftp(tmp_path, falso).uso_do_disco() == 85
    assert falso.entradas == ["df cloakbrowser\n"]


def test_sem_df_no_servidor_o_uso_do_disco_fica_desconhecido(tmp_path: Path):
    falso = SftpComSaida((1, "", "Couldn't get statvfs"), (1, "", "Couldn't get statvfs"))

    assert sftp(tmp_path, falso).uso_do_disco() is None


def test_na_pasta_local_listar_e_uso_do_disco(tmp_path: Path):
    (tmp_path / "comum" / "macs").mkdir(parents=True)
    (tmp_path / "comum" / "macs" / "x.json").write_text("{}")
    local = TransporteLocal(tmp_path)

    assert local.listar("comum/macs") == ["x.json"]
    assert local.listar("nao/existe") == []
    assert 0 <= local.uso_do_disco() <= 100
