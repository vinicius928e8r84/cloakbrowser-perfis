from __future__ import annotations

import base64
import hashlib
import hmac
import struct
import time


def _chave(segredo: str) -> bytes:
    texto = "".join(segredo.split()).upper().rstrip("=")
    if not texto:
        raise ValueError("O segredo do autenticador está vazio.")
    return base64.b32decode(texto + "=" * (-len(texto) % 8))


def codigo(segredo: str, instante: float | None = None, passo: int = 30, digitos: int = 6) -> str:
    contador = int((time.time() if instante is None else instante) // passo)
    resumo = hmac.new(_chave(segredo), struct.pack(">Q", contador), hashlib.sha1).digest()
    deslocamento = resumo[-1] & 0x0F
    numero = (struct.unpack(">I", resumo[deslocamento:deslocamento + 4])[0] & 0x7FFFFFFF) % (10 ** digitos)
    return str(numero).zfill(digitos)
