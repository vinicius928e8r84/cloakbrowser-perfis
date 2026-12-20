from __future__ import annotations

import asyncio


async def rodar(emprestimo) -> None:
    from . import aquecimento_agenda, atualizacao

    await asyncio.gather(emprestimo.repetir_reenvio(), aquecimento_agenda.repetir(), atualizacao.repetir())
