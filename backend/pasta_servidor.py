from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .servidor_restic import Restic
from .servidor_transporte import ErroDeTransporte

ID_DE_PERFIL = re.compile(r"^[A-Za-z0-9-]{1,64}$")
TAG_SEPARADA = "separada"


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


class TravaMudou(RuntimeError):
    def __init__(self, atual: Trava | None):
        super().__init__("A trava do perfil não é mais a que foi vista.")
        self.atual = atual


class SeparadaNaoEncontrada(LookupError):
    pass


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

    def gravar_registros(self, registros: dict[str, bytes]) -> None:
        self._transporte.gravar_varios(registros)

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

    def enviar_dados(
        self, perfil_id: str, raiz: Path, caminhos: list[str], mac: str, tags_extras: tuple[str, ...] = ()
    ) -> str:
        restic = self._com_restic()
        return restic.enviar(self._repositorio(perfil_id), raiz, [f"mac:{mac}", *tags_extras], caminhos)

    def forcar_liberacao(self, perfil_id: str, mac: str, esperada: Trava) -> Trava:
        pasta = self._pasta_da_trava(perfil_id)
        antiga = self.ler_trava(perfil_id)
        if antiga is None or (antiga.mac, antiga.desde) != (esperada.mac, esperada.desde):
            raise TravaMudou(antiga)
        quando = self._agora()
        registro = {"trava": asdict(antiga), "forcada_por": mac, "quando": quando}
        nome = f"{re.sub(r'[^0-9]', '', quando)}-{uuid.uuid4().hex[:6]}.json"
        self._transporte.gravar(f"{self._pasta_das_antigas(perfil_id)}/{nome}", json.dumps(registro).encode())
        self._transporte.remover_arquivo(f"{pasta}/dono.json")
        self._transporte.remover_pasta_vazia(pasta)
        return antiga

    def _pasta_das_antigas(self, perfil_id: str) -> str:
        return f"perfis/{_conferir_id(perfil_id)}/travas-antigas"

    def travas_antigas(self, perfil_id: str) -> list[dict]:
        pasta = self._pasta_das_antigas(perfil_id)
        registros = []
        for nome in self._transporte.listar(pasta):
            dados = self._transporte.ler(f"{pasta}/{nome}")
            try:
                registros.append(json.loads(dados or b""))
            except ValueError:
                continue
        return registros

    def versoes_normais(self, perfil_id: str) -> list[dict]:
        return [v for v in self.versoes(perfil_id) if TAG_SEPARADA not in v.get("tags", [])]

    def _pasta_das_escolhas(self, perfil_id: str) -> str:
        return f"perfis/{_conferir_id(perfil_id)}/separadas"

    def versoes_separadas(self, perfil_id: str) -> list[dict]:
        escolhidas = {nome.removesuffix(".json") for nome in self._transporte.listar(self._pasta_das_escolhas(perfil_id))}
        achadas = []
        for versao in self.versoes(perfil_id):
            tags = versao.get("tags", [])
            if TAG_SEPARADA in tags and versao["versao"] not in escolhidas:
                mac = next((t[4:] for t in tags if t.startswith("mac:")), "outro Mac")
                achadas.append({"versao": versao["versao"], "quando": versao["quando"], "mac": mac})
        return achadas

    def escolher_separada(self, perfil_id: str, versao: str, escolha: str, mac: str) -> None:
        if not any(s["versao"] == versao for s in self.versoes_separadas(perfil_id)):
            raise SeparadaNaoEncontrada("Essa versão separada não está mais à espera de uma escolha.")
        registro = {"escolha": escolha, "por": mac, "quando": self._agora()}
        self._transporte.gravar(f"{self._pasta_das_escolhas(perfil_id)}/{versao}.json", json.dumps(registro).encode())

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

