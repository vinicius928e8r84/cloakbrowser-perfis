from contextlib import contextmanager
import json
import os
from datetime import datetime, timezone
from threading import RLock
from uuid import UUID

from . import database

PROCESSO = "shopify_checkout_info"
ETAPAS = set("app_online app_clocap dynadot cloudflare criar_loja verificar_email 2fa dados moeda idioma mercado app disputas aftersell digital_product marca imagens tema produtos checkout dominio email_pedido politicas payments paypal pixel webhook email_marketing logins_externos".split())
_TRAVA = RLock()


def _arquivo(perfil):
    return database.DATA_DIR / "processos" / f"{UUID(str(perfil))}.json"


def ler(perfil):
    with _TRAVA:
        arquivo = _arquivo(perfil)
        return json.loads(arquivo.read_text()) if arquivo.exists() else {}


def atualizar(perfil, etapa, estado="concluido", origem="api", autor=None):
    if etapa not in ETAPAS or estado not in {"pendente", "em_andamento", "concluido", "erro"}:
        raise ValueError("Etapa ou estado inválido.")
    if origem not in {"manual", "api", "agente"}:
        raise ValueError("Origem inválida.")
    with _TRAVA:
        dados = ler(perfil)
        dados.setdefault(PROCESSO, {})[etapa] = {
            "estado": estado, "origem": origem, "autor": autor,
            "atualizado_em": datetime.now(timezone.utc).isoformat(),
        }
        arquivo = _arquivo(perfil)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        temporario = arquivo.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False))
        os.replace(temporario, arquivo)
        return dados


@contextmanager
def acompanhar(perfil, etapa):
    atualizar(perfil, etapa, "em_andamento")
    try:
        yield
    except Exception:
        atualizar(perfil, etapa, "erro")
        raise
    else:
        atualizar(perfil, etapa)
