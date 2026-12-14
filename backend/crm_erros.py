from __future__ import annotations

from contextlib import contextmanager

from fastapi import HTTPException


class ErroDoCrm(Exception):
    status = 422


class Invalido(ErroDoCrm):
    status = 422


class NaoEncontrado(ErroDoCrm):
    status = 404


class Conflito(ErroDoCrm):
    status = 409


class Proibido(ErroDoCrm):
    status = 403


class SemSessao(ErroDoCrm):
    status = 401


class MuitasTentativas(ErroDoCrm):
    status = 429


@contextmanager
def traduzindo():
    try:
        yield
    except ErroDoCrm as erro:
        raise HTTPException(status_code=erro.status, detail=str(erro)) from erro
