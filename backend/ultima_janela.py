import asyncio


async def _encerrar_se_vazio(contexto, encerrar):
    if contexto.pages:
        return
    await asyncio.sleep(0.35)
    if not contexto.pages:
        await encerrar()


def acompanhar(contexto, encerrar):
    async def ao_fechar(_):
        await _encerrar_se_vazio(contexto, encerrar)

    def observar(pagina):
        pagina.on("close", ao_fechar)

    contexto.on("page", observar)
    for pagina in contexto.pages:
        observar(pagina)
    if not contexto.pages:
        asyncio.create_task(_encerrar_se_vazio(contexto, encerrar))
