"""Conferência sem escrita: somente um elemento visível na origem esperada."""
from urllib.parse import urlsplit

from fastapi import HTTPException


def origem(url):
    partes = urlsplit(url)
    if partes.scheme != 'https' or not partes.hostname or partes.username or partes.password:
        return None
    return partes.hostname, partes.port or 443


async def conferir(pagina, site, rotulo, papel):
    try:
        esperado = origem(site)
        if not esperado or origem(pagina.url) != esperado:
            return 'origem_divergente'
    except ValueError:
        raise HTTPException(422, 'Origem inválida.')
    endereco = pagina.url
    alvo = pagina.get_by_role(papel, name=rotulo, exact=True)
    quantidade = await alvo.count()
    if quantidade != 1:
        return 'ambiguo' if quantidade else 'ausente'
    try:
        visivel = await alvo.is_visible()
        if origem(pagina.url) != esperado:
            return 'origem_divergente'
    except ValueError:
        return 'origem_divergente'
    if not visivel or pagina.url != endereco:
        return 'nao_confirmado'
    return 'visivel'
