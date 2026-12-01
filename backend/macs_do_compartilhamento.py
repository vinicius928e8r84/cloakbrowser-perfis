from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timezone

from .settings_store import load_settings, save_settings

CHAVE_ID = "mac_id"
PASTA = "comum/macs"
ID_DE_MAC = re.compile(r"^[A-Za-z0-9-]{1,64}$")
PAINEL_DA_REDE = "https://login.tailscale.com/admin/machines"


class MacDesconhecido(LookupError):
    pass


class MacProprio(ValueError):
    pass


def id_deste_mac() -> str:
    guardado = load_settings()
    atual = guardado.get(CHAVE_ID)
    if isinstance(atual, str) and ID_DE_MAC.match(atual):
        return atual
    guardado[CHAVE_ID] = secrets.token_hex(8)
    save_settings(guardado)
    return guardado[CHAVE_ID]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


def _caminho(mac_id: str) -> str:
    return f"{PASTA}/{mac_id}.json"


def _ler(pasta, mac_id: str) -> dict | None:
    dados = pasta.ler_registro(_caminho(mac_id))
    if dados is None:
        return None
    try:
        registro = json.loads(dados)
    except ValueError:
        return None
    return registro if isinstance(registro, dict) else None


def nome_do_aparelho(status: dict | None) -> str | None:
    eu = (status or {}).get("Self") or {}
    nome = (eu.get("DNSName") or "").rstrip(".").split(".")[0] or eu.get("HostName")
    return nome or None


def registrar(pasta, nome: str, status: dict | None, reentrar: bool = False) -> None:
    mac_id = id_deste_mac()
    aparelho = nome_do_aparelho(status)
    antes = _ler(pasta, mac_id) or {}
    registro = {
        "id": mac_id,
        "nome": nome,
        "desde": antes.get("desde") or _agora(),
        "aparelho": aparelho or antes.get("aparelho"),
        "fora": False if reentrar else bool(antes.get("fora")),
        "fora_em": None if reentrar else antes.get("fora_em"),
    }
    if registro != antes:
        pasta.gravar_registro(_caminho(mac_id), json.dumps(registro).encode("utf-8"))


def listar(pasta) -> list[dict]:
    meu = id_deste_mac()
    macs = []
    for arquivo in pasta.listar_registros(PASTA):
        if not arquivo.endswith(".json") or not ID_DE_MAC.match(arquivo[:-5]):
            continue
        registro = _ler(pasta, arquivo[:-5])
        if registro is None:
            continue
        macs.append(
            {
                "id": arquivo[:-5],
                "nome": str(registro.get("nome") or "Mac sem nome"),
                "desde": str(registro.get("desde") or ""),
                "este": arquivo[:-5] == meu,
                "fora": bool(registro.get("fora")),
                "fora_em": registro.get("fora_em"),
            }
        )
    return sorted(macs, key=lambda mac: (mac["desde"], mac["id"]))


def instrucao_para_tirar(aparelho: str | None, nome: str) -> str:
    quem = f'"{aparelho}"' if aparelho else f'o aparelho do {nome}'
    return (
        f"O Manager só marcou {nome} como fora; ele não tira o aparelho da rede privada. "
        f"Agora, no painel da rede privada ({PAINEL_DA_REDE}), procure {quem} e remova-o."
    )


def tirar(pasta, mac_id: str) -> dict:
    if not ID_DE_MAC.match(mac_id):
        raise MacDesconhecido("Esse Mac não está na lista.")
    if mac_id == id_deste_mac():
        raise MacProprio("Este Mac não pode se tirar. Peça para outro Mac que já entrou fazer isso.")
    registro = _ler(pasta, mac_id)
    if registro is None:
        raise MacDesconhecido("Esse Mac não está na lista.")
    if not registro.get("fora"):
        registro = {**registro, "fora": True, "fora_em": _agora()}
        pasta.gravar_registro(_caminho(mac_id), json.dumps(registro).encode("utf-8"))
    return {
        "id": mac_id,
        "nome": str(registro.get("nome") or "Mac sem nome"),
        "instrucao": instrucao_para_tirar(registro.get("aparelho"), str(registro.get("nome") or "esse Mac")),
    }
