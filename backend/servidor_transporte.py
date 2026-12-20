from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

SEM_CONEXAO = 255
CAMINHO_SEGURO = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
BASE_NO_SERVIDOR = "cloakbrowser"
ENDERECO_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,252}$")
CONTA_VALIDA = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}$")


class ErroDeTransporte(RuntimeError):
    pass


def validar_caminho(relativo: str) -> str:
    partes = relativo.split("/")
    if not CAMINHO_SEGURO.match(relativo) or any(parte in (".", "..") for parte in partes):
        raise ErroDeTransporte(f"Caminho recusado: {relativo!r}.")
    return relativo


class TransporteLocal:
    def __init__(self, raiz: Path):
        self.raiz = Path(raiz)

    def _caminho(self, relativo: str) -> Path:
        return self.raiz / validar_caminho(relativo)

    def testar(self) -> None:
        if not self.raiz.is_dir():
            raise ErroDeTransporte("A pasta de teste do servidor não existe.")

    def criar_pasta(self, relativo: str) -> bool:
        destino = self._caminho(relativo)
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            destino.mkdir()
        except FileExistsError:
            return False
        return True

    def ler(self, relativo: str) -> bytes | None:
        try:
            return self._caminho(relativo).read_bytes()
        except FileNotFoundError:
            return None

    def gravar(self, relativo: str, dados: bytes) -> None:
        destino = self._caminho(relativo)
        destino.parent.mkdir(parents=True, exist_ok=True)
        provisorio = destino.with_name(destino.name + ".novo")
        provisorio.write_bytes(dados)
        os.replace(provisorio, destino)

    def gravar_varios(self, registros: dict[str, bytes]) -> None:
        for relativo, dados in registros.items():
            self.gravar(relativo, dados)

    def existe(self, relativo: str) -> bool:
        return self._caminho(relativo).exists()

    def idade(self, relativo: str) -> float | None:
        try:
            return time.time() - self._caminho(relativo).stat().st_mtime
        except FileNotFoundError:
            return None

    def remover_arquivo(self, relativo: str) -> None:
        self._caminho(relativo).unlink(missing_ok=True)

    def remover_pasta_vazia(self, relativo: str) -> None:
        try:
            self._caminho(relativo).rmdir()
        except FileNotFoundError:
            return

    def listar(self, relativo: str) -> list[str]:
        pasta = self._caminho(relativo)
        if not pasta.is_dir():
            return []
        return sorted(item.name for item in pasta.iterdir())

    def uso_do_disco(self) -> int | None:
        uso = shutil.disk_usage(self.raiz)
        return round(100 * uso.used / (uso.used + uso.free))

    def repositorio_restic(self, relativo: str) -> str:
        return str(self._caminho(relativo))

    def opcoes_restic(self) -> list[str]:
        return []


SEGUNDOS_QUE_O_SFTP_ESCONDE = 60
MESES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _idade_da_linha(data: list[str]) -> float | None:
    mes, dia, hora_ou_ano = data
    if mes not in MESES or not dia.isdigit():
        return None
    agora = datetime.now()
    try:
        if ":" in hora_ou_ano:
            hora, minuto = (int(parte) for parte in hora_ou_ano.split(":"))
            marca = datetime(agora.year, MESES.index(mes) + 1, int(dia), hora, minuto)
            if marca > agora:
                marca = marca.replace(year=agora.year - 1)
        else:
            marca = datetime(int(hora_ou_ano), MESES.index(mes) + 1, int(dia))
    except ValueError:
        return None
    return time.time() - marca.timestamp() - SEGUNDOS_QUE_O_SFTP_ESCONDE


class TransporteSftp:
    def __init__(
        self,
        endereco: str,
        conta: str,
        known_hosts: Path,
        base: str = BASE_NO_SERVIDOR,
        executar=subprocess.run,
    ):
        if not ENDERECO_VALIDO.match(endereco) or not CONTA_VALIDA.match(conta):
            raise ErroDeTransporte("Endereço do servidor ou conta de arquivos inválidos.")
        self.endereco = endereco
        self.conta = conta
        self.known_hosts = Path(known_hosts)
        if '"' in str(self.known_hosts):
            raise ErroDeTransporte("A pasta de dados tem aspas no caminho; o ssh não a aceita.")
        self.base = validar_caminho(base)
        self._executar = executar

    def _opcoes_ssh(self) -> list[str]:
        return [
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes",
            "-o", f'UserKnownHostsFile="{self.known_hosts}"',
            "-o", "ConnectTimeout=10",
        ]

    def _remoto(self, relativo: str) -> str:
        return f"{self.base}/{validar_caminho(relativo)}"

    def comando_sftp(self) -> list[str]:
        return ["sftp", "-b", "-", *self._opcoes_ssh(), f"{self.conta}@{self.endereco}"]

    def _rodar(self, comandos: list[str]):
        try:
            feito = self._executar(
                self.comando_sftp(),
                input="\n".join(comandos) + "\n",
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as erro:
            raise ErroDeTransporte("Não consegui rodar o sftp.") from erro
        if feito.returncode == SEM_CONEXAO:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui falar com o servidor.")
        return feito

    def testar(self) -> None:
        feito = self._rodar(["pwd"])
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "O sftp de teste falhou.")

    def existe(self, relativo: str) -> bool:
        return self._rodar([f"ls {self._remoto(relativo)}"]).returncode == 0

    def idade(self, relativo: str) -> float | None:
        pai, _, nome = relativo.rpartition("/")
        feito = self._rodar([f"ls -ln {self._remoto(pai)}"])
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui ver a idade no servidor.")
        for linha in feito.stdout.splitlines():
            campos = linha.split()
            if len(campos) >= 9 and campos[-1].rstrip("/").rsplit("/", 1)[-1] == nome:
                return _idade_da_linha(campos[-4:-1])
        return None

    def _criar_os_pais(self, *relativos: str) -> list[str]:
        pais: dict[str, None] = {}
        for relativo in relativos:
            partes = self._remoto(relativo).split("/")
            pais.update(dict.fromkeys("/".join(partes[:n]) for n in range(1, len(partes))))
        return [f"-mkdir {pai}" for pai in pais]

    def criar_pasta(self, relativo: str) -> bool:
        feito = self._rodar([*self._criar_os_pais(relativo), f"mkdir {self._remoto(relativo)}"])
        if feito.returncode == 0:
            return True
        if self.existe(relativo):
            return False
        raise ErroDeTransporte(feito.stderr.strip() or "Não consegui criar a pasta no servidor.")

    def ler(self, relativo: str) -> bytes | None:
        with tempfile.TemporaryDirectory() as pasta:
            local = Path(pasta) / "dado"
            feito = self._rodar([f"get {self._remoto(relativo)} {local}"])
            if feito.returncode == 0:
                return local.read_bytes()
        if "No such file" in feito.stderr or not self.existe(relativo):
            return None
        raise ErroDeTransporte(feito.stderr.strip() or "Não consegui ler do servidor.")

    def gravar(self, relativo: str, dados: bytes) -> None:
        remoto = self._remoto(relativo)
        with tempfile.TemporaryDirectory() as pasta:
            local = Path(pasta) / "dado"
            local.write_bytes(dados)
            feito = self._rodar(
                [
                    *self._criar_os_pais(relativo),
                    f"put {local} {remoto}.novo",
                    f"-rm {remoto}",
                    f"rename {remoto}.novo {remoto}",
                ]
            )
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui gravar no servidor.")

    def gravar_varios(self, registros: dict[str, bytes]) -> None:
        if not registros:
            return
        comandos = self._criar_os_pais(*registros)
        with tempfile.TemporaryDirectory() as pasta:
            for numero, (relativo, dados) in enumerate(registros.items()):
                remoto = self._remoto(relativo)
                local = Path(pasta) / f"dado{numero}"
                local.write_bytes(dados)
                comandos += [f"put {local} {remoto}.novo", f"-rm {remoto}", f"rename {remoto}.novo {remoto}"]
            feito = self._rodar(comandos)
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui gravar no servidor.")

    def remover_arquivo(self, relativo: str) -> None:
        feito = self._rodar([f"-rm {self._remoto(relativo)}"])
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui remover no servidor.")

    def remover_pasta_vazia(self, relativo: str) -> None:
        feito = self._rodar([f"-rmdir {self._remoto(relativo)}"])
        if feito.returncode != 0:
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui remover no servidor.")

    def listar(self, relativo: str) -> list[str]:
        feito = self._rodar([f"ls -1 {self._remoto(relativo)}"])
        if feito.returncode != 0:
            if not self.existe(relativo):
                return []
            raise ErroDeTransporte(feito.stderr.strip() or "Não consegui listar a pasta no servidor.")
        nomes = []
        for linha in feito.stdout.splitlines():
            nome = linha.strip().rstrip("/").rsplit("/", 1)[-1]
            if nome and not linha.startswith("sftp>") and CAMINHO_SEGURO.match(nome) and nome not in (".", ".."):
                nomes.append(nome)
        return sorted(nomes)

    def uso_do_disco(self) -> int | None:
        for alvo in (f"df {self.base}", "df"):
            feito = self._rodar([alvo])
            if feito.returncode != 0:
                continue
            for linha in reversed(feito.stdout.splitlines()):
                numeros = linha.split()
                if len(numeros) >= 3 and all(n.isdigit() for n in numeros[:3]):
                    usado, livre = int(numeros[1]), int(numeros[2])
                    return round(100 * usado / (usado + livre)) if usado + livre else None
        return None

    def repositorio_restic(self, relativo: str) -> str:
        return f"sftp:{self.conta}@{self.endereco}:{self._remoto(relativo)}"

    def opcoes_restic(self) -> list[str]:
        ssh = shlex.join(
            ["ssh", *self._opcoes_ssh(), f"{self.conta}@{self.endereco}", "-s", "sftp"]
        )
        campo = f"sftp.command={ssh}".replace('"', '""')
        return ["-o", f'"{campo}"']
