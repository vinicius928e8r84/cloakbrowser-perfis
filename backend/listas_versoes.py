from __future__ import annotations

from fastapi import HTTPException

from . import listas_comuns, listas_registro, servidor_routes, versao_combinada
from .listas_diferenca import diferenca
from .servidor_transporte import ErroDeTransporte

DESLIGADO = "O compartilhamento está desligado neste Mac, então as versões anteriores não estão disponíveis."
NAO_MOSTROU = (
    "Não consegui falar com o servidor, então não consegui mostrar as versões anteriores. "
    "Confira se a rede privada está ligada."
)
JA_E_A_ATUAL = "Essa já é a versão atual das listas."
NAO_EXISTE = "Não achei essa versão das listas."


def _montar(achadas: list[listas_registro.Versao]) -> list[dict]:
    mostradas = []
    anterior = None
    for versao in achadas:
        mostradas.append(
            {
                "versao": versao.versao,
                "mac": versao.mac,
                "quando": versao.quando,
                "atual": versao is achadas[-1],
                "primeira": versao.versao == 1,
                "mudancas": diferenca(anterior.listas, versao.listas) if anterior else [],
            }
        )
        anterior = versao
    return mostradas[::-1]


def listar() -> dict:
    if not versao_combinada.ligado():
        raise HTTPException(409, DESLIGADO)
    pasta = servidor_routes.criar_pasta_servidor()
    try:
        achadas = listas_registro.legiveis(pasta)
    except ErroDeTransporte as erro:
        raise HTTPException(502, NAO_MOSTROU) from erro
    return {"versoes": _montar(achadas)}


def voltar(numero: int, versao_da_tela: int) -> dict:
    if not versao_combinada.ligado():
        raise HTTPException(409, listas_comuns.NAO_SALVOU_DESLIGADO)
    pasta = servidor_routes.criar_pasta_servidor()
    try:
        antiga = listas_registro.lida(pasta, numero)
        atual = listas_registro.ultima(pasta)
    except (ErroDeTransporte, listas_registro.RegistroIlegivel) as erro:
        raise HTTPException(502, listas_comuns.NAO_SALVOU) from erro
    if antiga is None:
        raise HTTPException(404, NAO_EXISTE)
    if atual is not None and atual.versao == antiga.versao:
        raise HTTPException(400, JA_E_A_ATUAL)
    return listas_comuns.salvar(versao_da_tela, antiga.listas)
