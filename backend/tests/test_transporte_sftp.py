import csv
import shlex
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


def sftp_command(opcoes: list[str]) -> list[str]:
    assert opcoes[0] == "-o"
    (campo,) = next(csv.reader([opcoes[1]]))
    assert campo.startswith("sftp.command=")
    return shlex.split(campo.removeprefix("sftp.command="))


def transporte(sftp, tmp_path: Path) -> TransporteSftp:
    return TransporteSftp("servidor-de-teste", "conta-de-teste", tmp_path / "known_hosts", executar=sftp)


def test_o_sftp_so_confia_na_chave_do_known_hosts_do_manager(tmp_path: Path):
    sftp = SftpDeMentira()

    transporte(sftp, tmp_path).testar()

    comando, entrada = sftp.chamadas[0]
    assert comando[0] == "sftp"
    assert "StrictHostKeyChecking=yes" in comando
    known_hosts = tmp_path / "known_hosts"
    assert f'UserKnownHostsFile="{known_hosts}"' in comando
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
    ssh = sftp_command(opcoes)
    assert ssh[0] == "ssh"
    assert "StrictHostKeyChecking=yes" in ssh
    assert ssh[-3:] == ["conta-de-teste@servidor-de-teste", "-s", "sftp"]


def test_known_hosts_em_pasta_com_espaco_vai_entre_aspas(tmp_path: Path):
    known_hosts = tmp_path / "Application Support" / "CloakBrowser Manager" / "known_hosts"
    sftp = SftpDeMentira()

    alvo = TransporteSftp("servidor-de-teste", "conta-de-teste", known_hosts, executar=sftp)
    alvo.testar()

    opcao = f'UserKnownHostsFile="{known_hosts}"'
    assert opcao in sftp.chamadas[0][0]
    assert opcao in sftp_command(alvo.opcoes_restic())


@pytest.mark.parametrize("caminho", ["../fora", "perfis/../../fora", "/absoluto", "com espaço", "a;b"])
def test_caminho_estranho_e_recusado(tmp_path: Path, caminho: str):
    with pytest.raises(ErroDeTransporte):
        transporte(SftpDeMentira(), tmp_path).criar_pasta(caminho)


@pytest.mark.parametrize(
    ("endereco", "conta"),
    [("-oProxyCommand=x", "conta-de-teste"), ("servidor de teste", "conta-de-teste"),
     ("servidor-de-teste", "-x"), ("servidor-de-teste", "a@b")],
)
def test_endereco_ou_conta_estranhos_nunca_chegam_ao_ssh(tmp_path: Path, endereco: str, conta: str):
    sftp = SftpDeMentira()

    with pytest.raises(ErroDeTransporte):
        TransporteSftp(endereco, conta, tmp_path / "known_hosts", executar=sftp)

    assert sftp.chamadas == []


def test_trava_sem_dono_nao_fica_para_tras_se_a_gravacao_falha(tmp_path: Path):
    from backend.pasta_servidor import PastaServidor
    from backend.servidor_transporte import TransporteLocal

    class GravaMal(TransporteLocal):
        def gravar(self, relativo, dados):
            raise ErroDeTransporte("caiu")

    transporte = GravaMal(tmp_path / "servidor")
    pasta = PastaServidor(transporte, None)

    with pytest.raises(ErroDeTransporte):
        pasta.pegar_trava("abc", "Mac A")

    assert pasta.ler_trava("abc") is None


class SftpQueListaArquivos(SftpDeMentira):
    def __init__(self, saida: str):
        super().__init__()
        self.saida = saida

    def __call__(self, comando, input="", **_):
        self.chamadas.append((comando, input))
        return subprocess.CompletedProcess(comando, 0, stdout=self.saida, stderr="")


def test_listar_devolve_so_os_nomes_ordenados_sem_o_eco_do_sftp(tmp_path: Path):
    sftp = SftpQueListaArquivos(
        "sftp> ls -1 cloakbrowser/comum/aquecimento\n"
        "cloakbrowser/comum/aquecimento/v000002\n"
        "cloakbrowser/comum/aquecimento/v000001\n"
    )

    assert transporte(sftp, tmp_path).listar("comum/aquecimento") == ["v000001", "v000002"]
    assert sftp.chamadas[0][1] == "ls -1 cloakbrowser/comum/aquecimento\n"


def test_listar_pasta_que_nao_existe_devolve_lista_vazia(tmp_path: Path):
    sftp = SftpDeMentira((1, "Can't ls: not found"), (1, "not found"))

    assert transporte(sftp, tmp_path).listar("comum/aquecimento") == []


def _linha(quando: str, nome: str = "v000002") -> str:
    return f"drwxr-xr-x    2 1000     1000         4096 {quando} {nome}\n"


def _idade(saida: str, tmp_path: Path, nome: str = "v000002") -> float | None:
    return transporte(SftpQueListaArquivos(saida), tmp_path).idade(f"comum/aquecimento/{nome}")


def test_idade_da_pasta_vem_da_data_que_o_sftp_mostra(tmp_path: Path):
    import time

    agora = time.localtime(time.time() - 600)
    mostrada = time.strftime("%b ", agora) + f"{agora.tm_mday:2d} " + time.strftime("%H:%M", agora)
    saida = _linha("Jan  1 00:00", "v000001") + _linha(mostrada)

    idade = _idade(saida, tmp_path)

    assert idade is not None
    assert 480 <= idade <= 660
    assert _idade(_linha("Mar  3  2020"), tmp_path) > 86400 * 365


def test_idade_de_pasta_que_nao_aparece_ou_data_estranha_e_desconhecida(tmp_path: Path):
    assert _idade(_linha("Jan  1 00:00", "v000001"), tmp_path, "v000001") is not None
    assert _idade(_linha("Jan  1 00:00", "v000001"), tmp_path) is None
    assert _idade(_linha("xxx  1 10:00"), tmp_path) is None
    assert _idade(_linha("Feb 31 10:00"), tmp_path) is None


def test_idade_com_erro_do_sftp_vira_erro_de_transporte(tmp_path: Path):
    with pytest.raises(ErroDeTransporte, match="timed out"):
        transporte(SftpDeMentira((255, "Connection timed out")), tmp_path).idade("comum/aquecimento/v000002")


def test_servidor_fora_do_alcance_ao_ler_e_listar_e_erro_e_nao_arquivo_que_falta(tmp_path: Path):
    fora = (255, "ssh: Could not resolve hostname servidor-de-teste")

    with pytest.raises(ErroDeTransporte, match="resolve hostname"):
        transporte(SftpDeMentira(fora, fora), tmp_path).ler("perfis/abc/trava/dono.json")
    with pytest.raises(ErroDeTransporte, match="resolve hostname"):
        transporte(SftpDeMentira(fora, fora), tmp_path).listar("perfis/abc/separadas")
    with pytest.raises(ErroDeTransporte, match="resolve hostname"):
        transporte(SftpDeMentira(fora), tmp_path).existe("perfis/abc")


def test_arquivo_que_falta_no_servidor_continua_sendo_none(tmp_path: Path):
    assert transporte(SftpDeMentira((1, "No such file or directory")), tmp_path).ler("perfis/abc/x.json") is None
    assert transporte(SftpDeMentira((1, "not found"), (1, "not found")), tmp_path).listar("perfis/abc") == []


def test_gravar_varios_manda_todos_os_registros_numa_chamada_so_do_sftp(tmp_path: Path):
    sftp = SftpDeMentira()

    transporte(sftp, tmp_path).gravar_varios({"comum/a.json": b"1", "comum/b.json": b"2"})

    assert len(sftp.chamadas) == 1
    comandos = [c for c in sftp.chamadas[0][1].splitlines() if not c.startswith("-mkdir ")]
    assert [c.split()[0] for c in comandos] == ["put", "-rm", "rename"] * 2
    assert "cloakbrowser/comum/a.json.novo" in comandos[0] and "cloakbrowser/comum/b.json.novo" in comandos[3]


def test_gravar_varios_que_falha_avisa_e_sem_registros_nem_chama_o_sftp(tmp_path: Path):
    sftp = SftpDeMentira((1, "caiu"))
    destino = transporte(sftp, tmp_path)

    destino.gravar_varios({})
    assert sftp.chamadas == []
    with pytest.raises(ErroDeTransporte):
        destino.gravar_varios({"comum/a.json": b"1"})


def _servidor_vazio(tmp_path: Path):
    from backend.tests.sftp_sobre_pasta import SftpSobrePasta

    raiz = tmp_path / "servidor-vazio" / "cloakbrowser"
    raiz.parent.mkdir()
    return raiz, transporte(SftpSobrePasta(raiz), tmp_path)


def test_gravar_num_servidor_vazio_cria_as_pastas_de_cima(tmp_path: Path):
    raiz, destino = _servidor_vazio(tmp_path)

    destino.gravar("comum/macs/mac-a.json", b"1")
    destino.gravar("comum/macs/mac-a.json", b"2")

    assert (raiz / "comum" / "macs" / "mac-a.json").read_bytes() == b"2"


def test_gravar_varios_num_servidor_vazio_cria_as_pastas_de_cada_registro(tmp_path: Path):
    raiz, destino = _servidor_vazio(tmp_path)

    destino.gravar_varios(
        {"comum/aquecimento-tentativas/a.json": b"1", "comum/catalogo/b.json": b"2", "comum/c.json": b"3"}
    )

    assert (raiz / "comum" / "aquecimento-tentativas" / "a.json").read_bytes() == b"1"
    assert (raiz / "comum" / "catalogo" / "b.json").read_bytes() == b"2"
    assert (raiz / "comum" / "c.json").read_bytes() == b"3"
