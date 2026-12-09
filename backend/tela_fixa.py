from __future__ import annotations

import logging
from typing import Any

from .profile_os import fingerprint_platform
from .runtime import RuntimeConfig

logger = logging.getLogger("cloakbrowser.manager.tela")

PROFUNDIDADE_POR_PLATAFORMA = {"macos": 30, "windows": 24}

SCRIPT = """
(() => {
  const profundidade = %d;
  for (const nome of ["colorDepth", "pixelDepth"]) {
    const original = Object.getOwnPropertyDescriptor(Screen.prototype, nome);
    if (!original) continue;
    const leitor = { get [nome]() { return profundidade; } };
    Object.defineProperty(Screen.prototype, nome, {
      ...original,
      get: Object.getOwnPropertyDescriptor(leitor, nome).get,
    });
  }
})();
"""


def profundidade_de_cor(profile: dict[str, Any], runtime: RuntimeConfig) -> int | None:
    if runtime.viewer_mode == "vnc":
        return None
    return PROFUNDIDADE_POR_PLATAFORMA[fingerprint_platform(profile, runtime.host_os)]


def script_da_tela(profile: dict[str, Any], runtime: RuntimeConfig) -> str | None:
    profundidade = profundidade_de_cor(profile, runtime)
    return None if profundidade is None else SCRIPT % profundidade


async def fixar_tela(context: Any, profile: dict[str, Any], runtime: RuntimeConfig) -> None:
    script = script_da_tela(profile, runtime)
    if script is None:
        return
    await context.add_init_script(script)
    for page in context.pages:
        try:
            await page.evaluate(script)
        except Exception as exc:
            logger.debug("Tela fixa não aplicada na aba aberta: %s", exc)
