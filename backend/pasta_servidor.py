from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .servidor_restic import Restic
from .servidor_transporte import ErroDeTransporte

ID_DE_PERFIL = re.compile(r"^[A-Za-z0-9-]{1,64}$")


class PerfilInvalido(ValueError):
    pass


class SemVersao(LookupError):
    pass


class SemRestic(RuntimeError):
    pass


@dataclass(frozen=True)
class Trava:
    mac: str
    desde: str


class TravaOcupada(RuntimeError):
    def __init__(self, trava: Trava):
        super().__init__(f"Perfil em uso por {trava.mac} desde {trava.desde}.")
        self.trava = trava


class TravaDeOutroMac(RuntimeError):
    def __init__(self, trava: Trava):
        super().__init__(f"A trava é de {trava.mac}.")
        self.trava = trava


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _conferir_id(perfil_id: str) -> str:
    if not ID_DE_PERFIL.match(perfil_id):
        raise PerfilInvalido("Identificador de perfil inválido.")
    return perfil_id


class PastaServidor:
    def __init__(self, transporte, restic: Restic | None, agora=_agora):
        self._transporte = transporte
        self._restic = restic
        self._agora = agora

    def _pasta_da_trava(self, perfil_id: str) -> str:
        return f"perfis/{_conferir_id(perfil_id)}/trava"

    def _repositorio(self, perfil_id: str) -> str:
        return self._transporte.repositorio_restic(f"perfis/{_conferir_id(perfil_id)}/restic")

    def _com_restic(self) -> Restic:
        if self._restic is None:
            raise SemRestic("Este Mac ainda não tem a senha do restic.")
        return self._restic

    def testar(self) -> None:
        self._transporte.testar()

    def existe(self, nome: str) -> bool:
        return self._transporte.existe(nome)

    def reservar(self, nome: str) -> bool:
        return self._transporte.criar_pasta(nome)

    def liberar_reserva(self, nome: str) -> None:
        self._transporte.remover_pasta_vazia(nome)

    def idade_do_registro(self, nome: str) -> float | None:
        return self._transporte.idade(nome)

    def ler_registro(self, nome: str) -> bytes | None:
        return self._transporte.ler(nome)

    def gravar_registro(self, nome: str, dados: bytes) -> None:
        self._transporte.gravar(nome, dados)

    def listar_registros(self, pasta: str) -> list[str]:
        return self._transporte.listar(pasta)

    def uso_do_disco(self) -> int | None:
        return self._transporte.uso_do_disco()

    def senha_abre_as_versoes(self) -> bool | None:
        restic = self._com_restic()
        for perfil_id in self._transporte.listar("perfis"):
            if not ID_DE_PERFIL.match(perfil_id):
                continue
            abriu = restic.abre(self._repositorio(perfil_id))
            if abriu is not None:
                return abriu
        return None

    def ler_trava(self, perfil_id: str) -> Trava | None:
        pasta = self._pasta_da_trava(perfil_id)
        dados = self._transporte.ler(f"{pasta}/dono.json")
        if dados is None:
            return Trava(mac="outro Mac", desde="") if self._transporte.existe(pasta) else None
        return Trava(**json.loads(dados))

    def pegar_trava(self, perfil_id: str, mac: str) -> Trava:
        pasta = self._pasta_da_trava(perfil_id)
        if not self._transporte.criar_pasta(pasta):
            raise TravaOcupada(self.ler_trava(perfil_id) or Trava(mac="outro Mac", desde=""))
        trava = Trava(mac=mac, desde=self._agora())
        try:
            self._transporte.gravar(f"{pasta}/dono.json", json.dumps(asdict(trava)).encode())
        except ErroDeTransporte:
            self._transporte.remover_pasta_vazia(pasta)
            raise
        return trava

    def soltar_trava(self, perfil_id: str, mac: str) -> None:
        pasta = self._pasta_da_trava(perfil_id)
        trava = self.ler_trava(perfil_id)
        if trava is None:
            return
        if trava.mac != mac:
            raise TravaDeOutroMac(trava)
        self._transporte.remover_arquivo(f"{pasta}/dono.json")
        self._transporte.remover_pasta_vazia(pasta)

    def enviar_versao(self, perfil_id: str, pasta: Path, mac: str) -> str:
        restic = self._com_restic()
        return restic.enviar(self._repositorio(perfil_id), pasta, [f"mac:{mac}"])

    def enviar_dados(self, perfil_id: str, raiz: Path, caminhos: list[str], mac: str) -> str:
        restic = self._com_restic()
        return restic.enviar(self._repositorio(perfil_id), raiz, [f"mac:{mac}"], caminhos)

    def baixar_parte(
        self,
        perfil_id: str,
        versao: str,
        subpasta: str,
        destino: Path,
        apagar: bool,
        progresso=None,
        cancelado=None,
    ) -> None:
        restic = self._com_restic()
        restic.baixar_parte(
            self._repositorio(perfil_id), versao, subpasta, destino, apagar, progresso, cancelado
        )

    def ler_arquivo(self, perfil_id: str, versao: str, caminho: str) -> bytes:
        return self._com_restic().ler_arquivo(self._repositorio(perfil_id), versao, caminho)

    def versoes(self, perfil_id: str) -> list[dict]:
        return self._com_restic().versoes(self._repositorio(perfil_id))

    def baixar_versao(self, perfil_id: str, destino: Path) -> dict:
        restic = self._com_restic()
        existentes = restic.versoes(self._repositorio(perfil_id))
        if not existentes:
            raise SemVersao("Este perfil ainda não tem versão no servidor.")
        mais_nova = existentes[-1]
        restic.baixar(self._repositorio(perfil_id), mais_nova, destino / mais_nova["versao"])
        return {"versao": mais_nova["versao"], "pasta": destino / mais_nova["versao"]}

