from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException

from . import catalogo, pasta_de_dados, servidor_routes, subida_extensoes
from . import database as db
from .servidor_transporte import ErroDeTransporte

logger = logging.getLogger("cloakbrowser.manager.subida")

PAROU = "A subida dos perfis parou por um erro inesperado. Os perfis seguem aguardando envio e o Manager tenta de novo."
SEM_SERVIDOR = (
    "Não consegui falar com o servidor agora. Os perfis continuam aguardando envio "
    "e o Manager tenta de novo sozinho."
)


def _no_servidor(perfil_id: str) -> bool:
    pasta = servidor_routes.criar_pasta_servidor()
    return (
        bool(pasta.versoes_normais(perfil_id))
        or catalogo.entrada_do_servidor(pasta, perfil_id) is not None
        or pasta.ler_trava(perfil_id) is not None
    )


def _conferir(pendente) -> None:
    catalogo.conferir(servidor_routes.criar_pasta_servidor(), pendente)


def _no_servidor_ou_502(funcao, *args):
    try:
        return funcao(*args)
    except HTTPException:
        raise
    except ErroDeTransporte as erro:
        raise HTTPException(502, SEM_SERVIDOR) from erro
    except Exception as erro:
        raise servidor_routes._traduzir(erro) from erro


class Subida:
    def __init__(self, emprestimo) -> None:
        self._em = emprestimo
        self.aberto = lambda perfil_id: False
        self._tarefa: asyncio.Task | None = None
        self._trancas: dict[str, asyncio.Lock] = {}
        self.posicao = 0
        self.total = 0
        self.atual: str | None = None
        self.erro: str | None = None

    def ativa(self) -> bool:
        return self._tarefa is not None and not self._tarefa.done()

    def estado(self) -> dict:
        aguardando = len(catalogo.sem_envio()) if catalogo.subida_ativa() else 0
        return {
            "ativo": self.ativa(),
            "posicao": self.posicao,
            "total": self.total,
            "atual": self.atual,
            "aguardando": aguardando,
            "erro": self.erro if aguardando else None,
        }

    def iniciar(self) -> bool:
        if self.ativa() or self._em.encerrando is not None or pasta_de_dados.moving_or_moved():
            return False
        if not catalogo.subida_ativa() or not catalogo.sem_envio():
            return False
        self._tarefa = asyncio.get_running_loop().create_task(self._rodar())
        return True

    async def _rodar(self) -> None:
        self.erro = None
        self.posicao = self.total = 0
        try:
            await asyncio.to_thread(_no_servidor_ou_502, _conferir, self._em.pendente)
            fila = [p for p in catalogo.sem_envio() if not self._em.pendente(p["id"]) and not self.aberto(p["id"])]
            self.total = len(fila)
            for posicao, perfil in enumerate(fila, 1):
                if self._em.encerrando is not None or not catalogo.subida_ativa():
                    break
                if self.aberto(perfil["id"]):
                    continue
                self.posicao, self.atual = posicao, perfil["name"]
                try:
                    await self.subir(perfil)
                except HTTPException as erro:
                    self.erro = str(erro.detail)
                    if erro.status_code == 502:
                        break
        except HTTPException as erro:
            self.erro = str(erro.detail)
        except Exception as erro:  # noqa: BLE001
            logger.warning("A subida dos perfis parou: %s", erro, exc_info=True)
            self.erro = PAROU
        finally:
            self.atual = None

    async def subir(self, perfil: dict) -> bool:
        perfil_id = perfil["id"]
        async with self._trancas.setdefault(perfil_id, asyncio.Lock()):
            if not catalogo.aguardando_envio(perfil_id) or self._em.pendente(perfil_id) or self._em.ocupado(perfil_id):
                return False
            try:
                await self._subir(perfil)
            except HTTPException:
                raise
            except Exception as erro:
                raise servidor_routes._traduzir(erro) from erro
            return True

    async def _subir(self, perfil: dict) -> None:
        perfil_id = perfil["id"]
        await asyncio.to_thread(self._copiar_extensoes, perfil_id)
        perfil.update(db.get_profile(perfil_id) or {})
        if await asyncio.to_thread(_no_servidor_ou_502, _no_servidor, perfil_id):
            await self._em.enviar_separada(perfil_id)
        else:
            await self._em.pegar_e_baixar(perfil, subindo=True)
            await self._em.enviar_e_soltar(perfil_id, propagar=True)

    def _copiar_extensoes(self, perfil_id: str) -> None:
        atual = db.get_profile(perfil_id)
        if atual is not None:
            self._em.avisos.extend(subida_extensoes.copiar_para_dentro(atual))
