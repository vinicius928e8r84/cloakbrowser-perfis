from __future__ import annotations

from urllib.parse import quote

from fastapi import Request
from fastapi.responses import PlainTextResponse

from . import informacoes_usuario_routes

_ENDERECOS_LOCAIS = {"127.0.0.1", "localhost", "::1"}
_CAMPOS_PERFIL = {
    "Básico": ("name", "fingerprint_seed", "notes", "tags"),
    "Rede": ("proxy", "timezone", "locale", "geoip", "transparent_proxy"),
    "Hardware": ("screen_width", "screen_height", "gpu_family"),
    "Navegador": (
        "humanize", "human_preset", "clipboard_sync", "auto_launch", "color_scheme",
        "launch_args", "extension_paths", "allow_3p_cookies", "search_engine",
        "capture_preview", "restore_session", "portable_cookies",
    ),
}
_ROTULOS = {
    "name": "Nome", "fingerprint_seed": "Fingerprint Seed", "notes": "Notas",
    "tags": "Etiquetas", "timezone": "Fuso horário", "locale": "Idioma do navegador",
    "screen_width": "Largura da tela", "screen_height": "Altura da tela", "gpu_family": "Família da GPU",
    "geoip": "GeoIP", "transparent_proxy": "Proxy transparente", "humanize": "Humanização",
    "human_preset": "Predefinição de humanização", "clipboard_sync": "Sincronizar área de transferência",
    "auto_launch": "Início automático", "color_scheme": "Esquema de cores",
    "launch_args": "Argumentos de inicialização", "extension_paths": "Extensões",
    "allow_3p_cookies": "Permitir cookies de terceiros", "search_engine": "Buscador",
    "capture_preview": "Capturar prévia", "restore_session": "Restaurar sessão",
    "portable_cookies": "Cookies portáteis", "first_name": "Nome", "last_name": "Sobrenome",
    "birth": "Data de nascimento", "ssn": "SSN", "ein": "EIN", "company_name": "Empresa",
    "address_country": "País", "address": "Endereço", "address_complement": "Complemento",
    "city": "Cidade", "address_region": "Estado ou região", "postal_code": "Código postal",
    "number": "Telefone", "email": "E-mail", "drive_link": "Link do Drive",
    "password": "Senha", "recovery_email": "E-mail de recuperação",
    "recovery_number": "Telefone de recuperação", "two_factor": "Autenticação de dois fatores",
    "apps": "Apps", "client_id": "Client ID", "client_secret": "Client Secret",
    "online_store": "Loja virtual", "redirect": "Redirecionamento",
    "gmail": "Gmail", "outlook": "Outlook", "shopify": "Shopify", "stripe": "Stripe",
    "facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok",
    "enabled": "Ativada", "platform": "Plataforma", "category": "Categoria", "format": "Formato",
    "use_profile_info": "Usar informações do perfil", "manual_info": "Informações manuais",
    "store_info": "Configurações da loja", "branding": "Identidade da marca",
    "product_catalog": "Catálogo de produtos", "marketing_channels": "Canais de marketing",
    "currency": "Moeda", "language": "Idioma", "market": "Mercado",
}


def acesso_local(request: Request) -> bool:
    return bool(
        request.client
        and request.client.host in _ENDERECOS_LOCAIS
        and request.url.hostname in _ENDERECOS_LOCAIS
        and request.headers.get("sec-fetch-site") != "cross-site"
    )


def nome_arquivo(categoria: str) -> str:
    return f"{categoria}.txt"


def _linhas(valor: object, nivel: int = 0) -> list[str]:
    margem = "  " * nivel
    if isinstance(valor, dict) and valor:
        return [
            linha
            for chave, item in valor.items()
            for linha in _campo(_ROTULOS.get(chave, chave.replace("_", " ").capitalize()), item, nivel)
        ]
    if isinstance(valor, list) and valor:
        return [linha for numero, item in enumerate(valor, 1) for linha in _campo(str(numero), item, nivel)]
    if valor is None or valor == "" or valor == {} or valor == []:
        return [f"{margem}—"]
    if isinstance(valor, bool):
        return [margem + ("Sim" if valor else "Não")]
    return [margem + linha for linha in str(valor).split("\n")]


def _campo(nome: str, valor: object, nivel: int) -> list[str]:
    margem = "  " * nivel
    if isinstance(valor, (list, dict)) and valor or isinstance(valor, str) and "\n" in valor:
        return [f"{margem}{nome}:", *_linhas(valor, nivel + 1)]
    return [f"{margem}{nome}: {_linhas(valor)[0]}"]


def _dados(categoria: str, perfil: dict, request: Request) -> dict:
    if categoria == "Perfil":
        return {grupo: {chave: perfil.get(chave) for chave in chaves} for grupo, chaves in _CAMPOS_PERFIL.items()}
    if categoria == "Contestação":
        return {}
    dados = informacoes_usuario_routes.carregar(perfil["id"], request)
    if categoria == "Logins":
        return dados.logins.model_dump(exclude_none=True)
    if categoria == "Loja":
        return dados.store_generation.model_dump(exclude_none=True) if dados.store_generation else {}
    return dados.model_dump(exclude={"logins", "store_generation"}, exclude_none=True)


def baixar(categoria: str, perfil: dict, request: Request) -> PlainTextResponse:
    dados = _dados(categoria, perfil, request)
    conteudo = _linhas(dados) if dados else ["Nenhuma informação cadastrada."]
    texto = "\n".join([categoria, f"Perfil: {perfil['name']}", "", *conteudo, ""])
    filename = quote(nome_arquivo(categoria))
    return PlainTextResponse(
        texto,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
