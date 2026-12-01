from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from contextlib import contextmanager

from .aquecimento_mao import Mao

logger = logging.getLogger("cloakbrowser.manager.aquecimento")

MUNDO = "aquecimento-mao"
BINDING = "maoDaPessoa"
FOLGA_EM_SEGUNDOS = 1.5

SCRIPT = """
(() => {
  const avisar = (tipo) => { try { globalThis.maoDaPessoa(tipo); } catch (erro) {} };
  for (const evento of ["mousedown", "wheel", "keydown", "touchstart"]) {
    window.addEventListener(evento, (e) => { if (e.isTrusted) avisar(evento); }, { capture: true, passive: true });
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") avisar("aba");
  });
})();
"""


class Observador:
    def __init__(self, mao: Mao, relogio: Callable[[], float] = time.monotonic):
        self.mao = mao
        self._relogio = relogio
        self._agindo = 0
        self._ate = 0.0
        self.sessoes: list = []
        self.outras_abas: Callable[[], int] = lambda: 0
        self.janela_minimizada: Callable[[], object] = lambda: False

    @contextmanager
    def agindo(self):
        self._agindo += 1
        try:
            yield
        finally:
            self._agindo -= 1
            self._ate = self._relogio() + FOLGA_EM_SEGUNDOS

    def ocupado(self) -> bool:
        return self._agindo > 0 or self._relogio() < self._ate

    def evento(self, tipo: str) -> None:
        if self.ocupado() or tipo not in ("mousedown", "wheel", "keydown", "touchstart"):
            return
        self.mao.mexeu()

    async def troca_de_aba(self) -> None:
        if self.ocupado() or self.outras_abas() < 1:
            return
        if await self.janela_minimizada():
            return
        self.mao.mexeu()

    def desligar(self) -> None:
        sessoes, self.sessoes = self.sessoes, []
        for sessao in sessoes:
            asyncio.ensure_future(_desligar(sessao))


async def _desligar(sessao) -> None:
    try:
        await sessao.detach()
    except Exception as erro:  # noqa: BLE001
        logger.debug("Aquecimento: não desliguei a sessão que percebe a mão: %s", erro)


async def observar(contexto, pagina, observador: Observador, principal: bool = True) -> None:
    try:
        sessao = await contexto.new_cdp_session(pagina)
        observador.sessoes.append(sessao)

        def chegou(dados: dict) -> None:
            if dados.get("name") != BINDING:
                return
            if dados.get("payload") == "aba":
                asyncio.ensure_future(observador.troca_de_aba())
            else:
                observador.evento(dados.get("payload", ""))

        async def minimizada() -> bool:
            try:
                janela = await sessao.send("Browser.getWindowForTarget")
                return janela.get("bounds", {}).get("windowState") == "minimized"
            except Exception:  # noqa: BLE001
                return False

        if principal:
            observador.janela_minimizada = minimizada
            observador.outras_abas = lambda: len([p for p in contexto.pages if p is not pagina])
        sessao.on("Runtime.bindingCalled", chegou)
        await sessao.send("Runtime.enable")
        await sessao.send("Page.enable")
        await sessao.send("Runtime.addBinding", {"name": BINDING, "executionContextName": MUNDO})
        await sessao.send(
            "Page.addScriptToEvaluateOnNewDocument", {"source": SCRIPT, "worldName": MUNDO, "runImmediately": True}
        )
    except Exception as erro:  # noqa: BLE001
        logger.warning("Aquecimento: não consegui perceber a mão da pessoa na janela: %s", erro)

