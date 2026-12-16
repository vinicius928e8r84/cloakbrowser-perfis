from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timezone

from fastapi import HTTPException

from . import diagnostics, navegador_atrasado, servidor_routes
from .atualizacao_release import REPOSITORIO
from .navegador_parado import CANAL, CHAVE_FIXADA, VARIAVEL_VERSAO
from .servidor_transporte import ErroDeTransporte
from .settings_store import load_settings, save_settings

logger = logging.getLogger("cloakbrowser.manager.versao")

CHAVE_LIGADO = "compartilhamento_ligado"
REGISTRO = "comum/versao-combinada.json"
PAGINA_DA_VERSAO = f"https://github.com/{REPOSITORIO}/releases/tag/v"
ULTIMA_DO_MANAGER = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
VERSAO_VALIDA = re.compile(r"^\d+(\.\d+){1,5}$")

DESLIGADO = "O compartilhamento está desligado neste Mac, então não há versão combinada a conferir."
SEM_CHAVE_PRO = (
    "A versão exata do navegador depende da chave Pro. "
    "Coloque a chave em Configurações › Software › Este Mac e tente de novo."
)
SEM_COMBINADA = (
    "Ainda não há versão combinada no servidor. "
    'Depois de testar este Mac, use "Combinar esta versão".'
)
ILEGIVEL = (
    "O registro da versão combinada no servidor está ilegível, então não há versão combinada. "
    'Use "Combinar esta versão" para gravar de novo.'
)
AVISO_DE_VOLTA = (
    "A versão combinada é mais nova do que a deste Mac. "
    "Perfis abertos na versão nova podem não abrir na antiga. Confirme para combinar mesmo assim."
)


class VersaoDiferente(ValueError):
    pass


class RegistroIlegivel(ValueError):
    pass


@dataclass(frozen=True)
class Combinada:
    manager: str
    navegador: str
    por: str
    quando: str


def ligado(guardado: dict | None = None) -> bool:
    guardado = load_settings() if guardado is None else guardado
    return guardado.get(CHAVE_LIGADO) is True


def ligar(valor: bool) -> bool:
    guardado = load_settings()
    guardado[CHAVE_LIGADO] = bool(valor)
    save_settings(guardado)
    return ligado(guardado)


def versao_do_manager() -> str:
    return diagnostics.app_version().removeprefix("v")


def navegador_local() -> str | None:
    try:
        from cloakbrowser.config import (
            get_effective_version,
            normalize_requested_version,
        )

        return normalize_requested_version() or get_effective_version(CANAL)
    except Exception:  # noqa: BLE001
        return None


def tier_da_licenca() -> str:
    from .browser_instance import browser_mgr

    return browser_mgr.license_tier


def chave_da_licenca() -> str | None:
    from .browser_instance import browser_mgr

    return browser_mgr.license_key


def baixar_navegador_oficial(versao: str) -> None:
    from cloakbrowser.download import ensure_binary

    ensure_binary(license_key=chave_da_licenca(), browser_version=versao, release_channel=CANAL)


def ultimo_navegador() -> str | None:
    from cloakbrowser.license import get_pro_latest_version

    return get_pro_latest_version(CANAL)


def ultimo_manager() -> str | None:
    import httpx

    resposta = httpx.get(ULTIMA_DO_MANAGER, timeout=5.0, headers={"Accept": "application/vnd.github+json"})
    resposta.raise_for_status()
    return str(resposta.json().get("tag_name") or "").removeprefix("v") or None


def _numeros(versao: str) -> tuple[int, ...]:
    return tuple(int(parte) for parte in re.findall(r"\d+", versao))


def _mais_nova(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return _numeros(a) > _numeros(b)


def ler_combinada(pasta) -> Combinada | None:
    dados = pasta.ler_registro(REGISTRO)
    if dados is None:
        return None
    try:
        bruto = json.loads(dados)
        combinada = Combinada(**{campo: str(bruto[campo]) for campo in Combinada.__dataclass_fields__})
    except (ValueError, KeyError, TypeError) as erro:
        raise RegistroIlegivel(ILEGIVEL) from erro
    if not VERSAO_VALIDA.match(combinada.navegador):
        raise RegistroIlegivel(ILEGIVEL)
    return combinada


def _peca_do_manager(local: str, combinada: str) -> dict:
    url = PAGINA_DA_VERSAO + combinada if VERSAO_VALIDA.match(combinada) else None
    return {
        "peca": "manager",
        "local": local,
        "combinada": combinada,
        "acao": "baixar_manager" if url else None,
        "url": url,
        "mensagem": f"O Manager deste Mac é o {local}, e o combinado é o {combinada}.",
    }


def _peca_do_navegador(local: str | None, combinada: str, tier: str) -> dict:
    tem = local or "nenhum"
    return {
        "peca": "navegador",
        "local": local,
        "combinada": combinada,
        "acao": "baixar_navegador" if tier == "pro" else None,
        "url": None,
        "mensagem": f"O navegador deste Mac é o {tem}, e o combinado é o {combinada}.",
    }


def _pecas_que_diferem(local: dict, combinada: Combinada, tier: str) -> list[dict]:
    pecas = []
    if local["manager"] != combinada.manager:
        pecas.append(_peca_do_manager(local["manager"], combinada.manager))
    if tier != "none" and local["navegador"] != combinada.navegador:
        pecas.append(_peca_do_navegador(local["navegador"], combinada.navegador, tier))
    return pecas


def _voltaria(local: dict, combinada: Combinada | None) -> bool:
    if combinada is None:
        return False
    return _mais_nova(combinada.manager, local["manager"]) or _mais_nova(
        combinada.navegador, local["navegador"]
    )


def _resposta(base: dict, estado: str, mensagem: str, **extra) -> dict:
    return {**base, "estado": estado, "mensagem": mensagem, **extra}


def ler_do_servidor() -> tuple[Combinada | None, str | None]:
    try:
        return ler_combinada(servidor_routes.criar_pasta_servidor()), None
    except RegistroIlegivel as erro:
        return None, str(erro)
    except HTTPException as erro:
        return None, str(erro.detail)
    except ErroDeTransporte:
        return None, servidor_routes.FORA_DO_ALCANCE


def conferir() -> dict:
    guardado = load_settings()
    tier = tier_da_licenca()
    local = {"manager": versao_do_manager(), "navegador": navegador_local()}
    base = {"ligado": ligado(guardado), "local": local, "combinada": None, "pecas": [], "volta": False}
    if not base["ligado"]:
        return _resposta(base, "desligado", DESLIGADO)
    combinada, problema = ler_do_servidor()
    if combinada is None and problema in (None, ILEGIVEL):
        return _resposta(base, "sem_combinada", problema or SEM_COMBINADA)
    if combinada is None:
        return _resposta(base, "sem_servidor", problema or "")
    base = {**base, "combinada": asdict(combinada), "volta": _voltaria(local, combinada)}
    pecas = _pecas_que_diferem(local, combinada, tier)
    if pecas:
        return _resposta(base, "difere", " ".join(p["mensagem"] for p in pecas), pecas=pecas)
    if tier == "none":
        return _resposta(base, "sem_chave", SEM_CHAVE_PRO)
    return _resposta(base, "igual", "Este Mac está na versão combinada.")


def texto_da_recusa(estado: dict) -> str:
    from . import atualizacao

    nomes = {p["peca"]: p for p in estado["pecas"]}
    como = []
    if "navegador" in nomes:
        como.append(
            atualizacao.frase_da_recusa("navegador")
            or (
                'Em Configurações › Compartilhamento, use "Baixar a versão combinada".'
                if nomes["navegador"]["acao"]
                else "A versão exata do navegador depende da chave Pro."
            )
        )
    if "manager" in nomes:
        como.append(
            atualizacao.frase_da_recusa("manager")
            or 'Em Configurações › Compartilhamento, use "Baixar o Manager combinado".'
        )
    return f"O perfil não foi aberto. {estado['mensagem']} {' '.join(como)}"


async def exigir_versao_combinada(*, perfil_id: str | None = None, aquecimento: bool = False) -> None:
    if not ligado():
        return
    from . import atualizacao, pasta_pessoal

    if atualizacao.reiniciando():
        raise VersaoDiferente(atualizacao.RECUSA_DO_NOVO)
    if perfil_id is not None and pasta_pessoal.privado(perfil_id):
        return
    estado = await asyncio.to_thread(conferir)
    if estado["estado"] == "difere":
        if aquecimento and os.environ.get("CLOCAP_AQUECIMENTO_MANAGERS"):
            local, grupo = estado["local"], estado["combinada"]
            par = f"{local['manager']}:{grupo['manager']}"
            if (os.environ["CLOCAP_AQUECIMENTO_MANAGERS"] == par
                    and local["navegador"] and local["navegador"] == grupo["navegador"]
                    and [p["peca"] for p in estado["pecas"]] == ["manager"]
                    and tier_da_licenca() != "none"):
                return
        raise VersaoDiferente(texto_da_recusa(estado))


def _exigir_ligado() -> None:
    if not ligado():
        raise HTTPException(409, DESLIGADO)


def combinar(pasta, mac: str, confirmar: bool) -> dict:
    _exigir_ligado()
    if tier_da_licenca() == "none":
        raise HTTPException(409, SEM_CHAVE_PRO)
    local = {"manager": versao_do_manager(), "navegador": navegador_local()}
    if not local["navegador"]:
        raise HTTPException(409, "Este Mac ainda não tem navegador baixado, então não há versão a combinar.")
    atual = ler_combinada_ou_nada(pasta)
    if _voltaria(local, atual) and not confirmar:
        raise HTTPException(409, AVISO_DE_VOLTA)
    nova = Combinada(local["manager"], local["navegador"], mac, datetime.now(UTC).isoformat(timespec="seconds"))
    pasta.gravar_registro(REGISTRO, json.dumps(asdict(nova)).encode())
    return conferir()


def ler_combinada_ou_nada(pasta) -> Combinada | None:
    try:
        return ler_combinada(pasta)
    except RegistroIlegivel:
        return None


def baixar_combinado(pasta) -> dict:
    _exigir_ligado()
    if tier_da_licenca() != "pro":
        raise HTTPException(409, SEM_CHAVE_PRO)
    combinada = ler_combinada_ou_nada(pasta)
    if combinada is None:
        raise HTTPException(409, SEM_COMBINADA)
    if navegador_local() != combinada.navegador:
        try:
            baixar_navegador_oficial(combinada.navegador)
        except Exception as erro:  # noqa: BLE001
            logger.warning("Download da versão combinada falhou: %s", erro)
            raise HTTPException(
                502, "Não consegui baixar a versão combinada do navegador agora. Tente de novo em instantes."
            ) from erro
    guardado = load_settings()
    guardado[CHAVE_FIXADA] = combinada.navegador
    save_settings(guardado)
    os.environ[VARIAVEL_VERSAO] = combinada.navegador
    return conferir()


def novidades() -> dict:
    local = navegador_local()
    navegador = None
    atrasado = None
    if tier_da_licenca() != "none":
        ultimo = _procurar(ultimo_navegador, lambda novo: True)
        navegador = ultimo if _mais_nova(ultimo, local) else None
        atrasado = atraso_do_navegador(ler_do_servidor()[0], ultimo, local) if ligado() else None
    manager = _procurar(ultimo_manager, lambda novo: _mais_nova(novo, versao_do_manager()))
    return {
        "navegador_novo": navegador,
        "manager_novo": manager,
        "url_do_manager": PAGINA_DA_VERSAO + manager if manager else None,
        "navegador_atrasado": atrasado,
    }


def atraso_do_navegador(combinada: Combinada | None, ultimo: str | None, local: str | None) -> dict | None:
    if combinada is None:
        return None
    return navegador_atrasado.atraso(combinada.navegador, ultimo, local)


def _procurar(consulta, vale) -> str | None:
    try:
        achada = consulta()
    except Exception as erro:  # noqa: BLE001
        logger.info("Consulta de versão nova falhou: %s", erro)
        return None
    return achada if achada and vale(achada) else None
