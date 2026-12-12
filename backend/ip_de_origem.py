from __future__ import annotations

import asyncio
import logging
from time import monotonic

_logger = logging.getLogger(__name__)
_lock = asyncio.Lock()
_cached: str | None = None
_valid_until = 0.0


async def ip_publico() -> str | None:
    global _cached, _valid_until
    async with _lock:
        if monotonic() < _valid_until:
            return _cached
        try:
            from cloakbrowser.geoip import resolve_proxy_exit_ip

            _cached = await asyncio.wait_for(asyncio.to_thread(resolve_proxy_exit_ip, None), timeout=3)
        except Exception:
            _logger.debug("Não consegui consultar o IP público deste computador.", exc_info=True)
            _cached = None
        _valid_until = monotonic() + (60 if _cached else 10)
        return _cached
