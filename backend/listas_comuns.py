from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from . import listas_registro, servidor_config, servidor_routes, versao_combinada
from .servidor_transporte import ErroDeTransporte

DESLIGADO = "O compartilhamento está desligado neste Mac, então as listas comuns não estão disponíveis."
SEM_SERVIDOR_LEITURA = (
    "Sem servidor: você está vendo a última cópia que este Mac guardou, só para ler. "
    "Confira se a rede privada está ligada."
)
SEM_SERVIDOR_E_SEM_COPIA = (
    "Não consegui falar com o servidor e este Mac ainda não guardou uma cópia das listas. "
    "Confira se a rede privada está ligada."
)
NAO_SALVOU = (
    "Não consegui falar com o servidor, então as listas não foram salvas. "
    "Suas mudanças continuam na tela; confira se a rede privada está ligada e tente de novo."
)
NAO_SALVOU_DESLIGADO = "O compartilhamento está desligado neste Mac, então as listas não foram salvas."
PREPARANDO = "Outro Mac está preparando as listas agora. Tente de novo em instantes."
SALVANDO_AGORA = (
    "Outro Mac está salvando as listas agora. Suas mudanças continuam aqui embaixo; "
    "recarregue e faça de novo."
)


def arquivo_da_copia() -> Path:
    return servidor_config.pasta_do_servidor() / "listas-comuns.json"


def guardar_copia(versao: listas_registro.Versao) -> dict:
    copia = {
        "versao": versao.versao,
        "mac": versao.mac,
        "quando": versao.quando,
        "listas": versao.listas,
        "copiada_em": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    destino = arquivo_da_copia()
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_name(destino.name + ".novo")
    provisorio.write_text(json.dumps(copia), encoding="utf-8")
    os.replace(provisorio, destino)
    return copia


def ler_copia() -> dict | None:
    try:
        copia = json.loads(arquivo_da_copia().read_text(encoding="utf-8"))
        listas_registro.validar(copia["listas"])
        return {campo: copia[campo] for campo in ("versao", "mac", "quando", "listas", "copiada_em")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _resposta(estado: str, mensagem: str, copia: dict | None, somente_leitura: bool) -> dict:
    mostrada = copia or {}
    return {
        "estado": estado,
        "mensagem": mensagem,
        "somente_leitura": somente_leitura,
        "versao": mostrada.get("versao"),
        "mac": mostrada.get("mac"),
        "quando": mostrada.get("quando"),
        "copiada_em": mostrada.get("copiada_em"),
        "listas": mostrada.get("listas"),
    }


def _sem_servidor(mensagem: str | None = None) -> dict:
    copia = ler_copia()
    padrao = SEM_SERVIDOR_LEITURA if copia else SEM_SERVIDOR_E_SEM_COPIA
    return _resposta("sem_servidor", mensagem or padrao, copia, True)


def _ler_ou_semear(pasta, mac: str) -> listas_registro.Versao:
    atual = listas_registro.ultima(pasta)
    if atual is None:
        listas_registro.semear(pasta, mac)
        atual = listas_registro.ultima(pasta)
    if atual is None:
        raise listas_registro.RegistroIlegivel(PREPARANDO)
    return atual


def atualizar_copia(pasta, mac: str) -> dict:
    return guardar_copia(_ler_ou_semear(pasta, mac))


def conferir() -> dict:
    if not versao_combinada.ligado():
        return _resposta("desligado", DESLIGADO, ler_copia(), True)
    mac = servidor_routes.nome_deste_mac()
    try:
        copia = atualizar_copia(servidor_routes.criar_pasta_servidor(), mac)
    except HTTPException as erro:
        return _sem_servidor(None if copia_existe() else str(erro.detail))
    except ErroDeTransporte:
        return _sem_servidor()
    except listas_registro.RegistroIlegivel as erro:
        return _sem_servidor(str(erro))
    return _resposta("ok", "", copia, False)


def copia_existe() -> bool:
    return ler_copia() is not None


def _quando(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%H:%M")
    except ValueError:
        return "há pouco"


def _aviso_de_conflito(atual: listas_registro.Versao | None) -> str:
    if atual is None:
        return SALVANDO_AGORA
    return (
        f"{atual.mac} mudou as listas às {_quando(atual.quando)} enquanto você editava. "
        "Suas mudanças continuam aqui embaixo; recarregue e faça de novo."
    )


def salvar(versao_da_tela: int, listas: object) -> dict:
    if not versao_combinada.ligado():
        raise HTTPException(409, NAO_SALVOU_DESLIGADO)
    mac = servidor_routes.nome_deste_mac()
    try:
        nova = listas_registro.salvar(servidor_routes.criar_pasta_servidor(), mac, versao_da_tela, listas)
    except listas_registro.ListaInvalida as erro:
        raise HTTPException(400, str(erro)) from erro
    except listas_registro.OutroSalvouAntes as erro:
        raise HTTPException(409, _aviso_de_conflito(erro.atual)) from erro
    except (ErroDeTransporte, listas_registro.RegistroIlegivel) as erro:
        raise HTTPException(502, NAO_SALVOU) from erro
    return _resposta("ok", "", guardar_copia(nova), False)
