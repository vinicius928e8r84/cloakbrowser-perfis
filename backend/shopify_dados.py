from __future__ import annotations

import re
from dataclasses import dataclass

from . import shopify_navegador as nav
from .informacoes_usuario_routes import InformacoesUsuario


@dataclass(frozen=True, repr=False)
class DadosConta:
    email: str
    senha: str
    primeiro_nome: str
    sobrenome: str
    nome_loja: str
    totp: str = ""


def _limpar_nome(texto: str, limite: int = 50) -> str:
    limpo = re.sub(r"[^A-Za-z0-9À-ÿ ]+", " ", texto or "")
    limpo = re.sub(r"\s+", " ", limpo).strip()
    return limpo[:limite] or "Shop"


def dados_da_conta(dados: InformacoesUsuario, nome_perfil: str) -> DadosConta:
    outlook = dados.logins.outlook
    if not outlook or not outlook.email.strip() or not outlook.password:
        raise nav.ErroShopify("Preencha o e-mail e a senha do Outlook no perfil.", manual=True)
    shopify = dados.logins.shopify
    email = shopify.email.strip() if shopify and shopify.email.strip() else outlook.email.strip()
    if email.lower() != outlook.email.strip().lower():
        raise nav.ErroShopify("Use na Shopify o mesmo e-mail cadastrado no Outlook do perfil.", manual=True)
    senha = shopify.password if shopify and shopify.password else outlook.password
    if not dados.first_name.strip() or not dados.last_name.strip():
        raise nav.ErroShopify("Preencha o nome e o sobrenome do perfil para criar a conta.", manual=True)
    marca = ""
    loja = dados.store_generation
    if loja and loja.store_info:
        if loja.store_info.branding:
            marca = loja.store_info.branding.generated_brand
        marca = marca or loja.store_info.brand
    return DadosConta(
        email=email,
        senha=senha or "",
        primeiro_nome=dados.first_name.strip(),
        sobrenome=dados.last_name.strip(),
        nome_loja=_limpar_nome(marca or nome_perfil or "Shop"),
        totp=(shopify.two_factor if shopify else "").strip(),
    )
