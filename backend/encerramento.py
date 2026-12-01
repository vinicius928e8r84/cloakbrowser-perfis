from __future__ import annotations

import asyncio
import logging

logger = logging.getLogger("cloakbrowser.manager.encerramento")

_tarefas: set[asyncio.Task] = set()


async def _fechar_e_sair(gerente, sair) -> None:
    try:
        await gerente.cleanup_all()
    except Exception as erro:  # noqa: BLE001
        logger.warning("Erro ao fechar os perfis antes de sair: %s", erro)
    finally:
        sair()


def iniciar(gerente, sair) -> int:
    enviando = len(gerente.running) if gerente.emprestimo.ligado() else 0
    if not enviando:
        sair()
        return 0
    gerente.emprestimo.encerrando = {"enviando": enviando}
    tarefa = asyncio.create_task(_fechar_e_sair(gerente, sair))
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)
    return enviando
