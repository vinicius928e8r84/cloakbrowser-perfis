import re
import shutil
from contextvars import ContextVar
from pathlib import Path
from threading import Event
from uuid import uuid4

from . import processos_perfil


class Interrompida(Exception):
    pass


parada: ContextVar[Event | None] = ContextVar('parada_loja', default=None)


def verificar():
    sinal = parada.get()
    if sinal and sinal.is_set():
        raise Interrompida


def apagar(raiz: Path, estado: dict):
    from .loja_infoprodutos import gravar_json

    referencia = estado['referencia']
    if not re.fullmatch('[0-9a-f]{24}', referencia) or raiz.is_symlink():
        raise ValueError('Referência de loja inválida.')
    pasta = raiz / referencia
    if pasta.exists():
        shutil.rmtree(pasta)
    (raiz.parent / 'registro' / f'{raiz.name}-{referencia}.json').unlink(missing_ok=True)
    processos_perfil.reiniciar_geracao(raiz.name)
    gravar_json(raiz / 'estado.json', {'etapa': 'idle', 'ciclo': uuid4().hex})
