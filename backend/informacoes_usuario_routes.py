from __future__ import annotations

from datetime import date
from hashlib import sha256
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from . import chaveiro, crm_identidade, database, planos
from .runtime import default_data_dir

router = APIRouter()
SERVICO = "CloakBrowser Manager: informações do usuário"
DESCRICAO = "as informações do usuário"


class Login(BaseModel):
    email: str = ""
    password: str = ""
    recovery_email: str = ""
    recovery_number: str = ""
    two_factor: str = ""


class ShopifyApp(BaseModel):
    domain: str = ""
    client_id: str = ""
    client_secret: str = ""


class AppLojaOnline(ShopifyApp):
    access_token: str = ""


class ShopifyApps(BaseModel):
    online_store: AppLojaOnline | None = None
    redirect: ShopifyApp | None = None


class ShopifyLogin(Login):
    recovery_codes: str = ""
    apps: ShopifyApps | None = None


class Logins(BaseModel):
    gmail: Login | None = None
    outlook: Login | None = None
    shopify: ShopifyLogin | None = None
    stripe: Login | None = None
    facebook: Login | None = None
    instagram: Login | None = None
    tiktok: Login | None = None


class DadosUsuario(BaseModel):
    first_name: str = ""
    last_name: str = ""
    birth: str = ""
    expiration: str = ""
    ssn: str = ""
    address_country: str = ""
    address: str = ""
    address_complement: str = ""
    city: str = ""
    address_region: str = ""
    postal_code: str = ""
    ein: str = ""
    company_name: str = ""
    number: str = ""
    email: str = ""
    drive_link: str = ""

    @field_validator("expiration")
    @classmethod
    def validar_expiracao(cls, valor: str) -> str:
        return date.fromisoformat(valor).isoformat() if valor else ""


class StoreMarketing(BaseModel):
    phone: str = ""
    public_address: str = Field(default='', max_length=240)
    business_type: str = Field(default='', max_length=80)
    delivery_hours: str = Field(default='', pattern=r'^([1-9][0-9]{0,3})?$')
    domain: str | None = None
    email: str | None = None
    facebook: str = ""
    instagram: str = ""
    whatsapp: str | None = None
    tiktok: str = ""
    sms: str | None = None
    twitter: str = ""


class StoreProduct(BaseModel):
    id: str
    name: str = ""
    kind: str = Field(min_length=1)
    price: str = ""
    quantity: int | None = Field(default=1, ge=1)


class StoreBranding(BaseModel):
    generated_brand: str = ""
    generated_niche: str = ""
    alternate_names: str = ""
    subniche: str = ""
    audience: str = ""
    product_categories: str = ""
    value_proposition: str = ""
    archetype: str = ""
    voice: str = ""
    approved_claims: str = ""
    words_to_avoid: str = ""
    slogan: str = ""
    alternate_slogans: str = ""
    short_description: str = ""
    long_description: str = ""
    about: str = ""
    heading_font: str = ""
    body_font: str = ""
    logo_url: str = ""
    logo_brief: str = ""
    seo_title: str = ""
    seo_description: str = ""
    primary_color: str = ""
    accent_color: str = ""
    background_color: str = ""
    text_color: str = ""
    secondary_colors: list[str] = Field(default_factory=list)


class RegistroVerificacaoLoja(BaseModel):
    occurrence: int = Field(strict=True, ge=1, le=4)
    day: date


class ContagemVerificacaoLoja(BaseModel):
    count: int = Field(strict=True, ge=0, le=4)
    history: list[RegistroVerificacaoLoja] = Field(default_factory=list)


class VerificacaoLoja(BaseModel):
    unverified: bool = True
    verified: ContagemVerificacaoLoja
    denied: ContagemVerificacaoLoja

    @model_validator(mode="before")
    @classmethod
    def ler_previa_anterior(cls, dados):
        if isinstance(dados, dict) and isinstance(dados.get("unverified"), dict) and isinstance(dados.get("denied"), bool):
            return {**dados, "unverified": dados["denied"], "denied": dados["unverified"]}
        return dados


class StoreInfo(BaseModel):
    use_defaults: bool = True
    store_theme: str = ""
    language: str = ""
    currency: str = ""
    market: str = ""
    timezone: str = ""
    niche: str = ""
    random_niche: bool | None = None
    brand: str = ""
    random_brand: bool | None = None
    verification_count: int = Field(default=0, strict=True, ge=0, le=4)
    verification: VerificacaoLoja | None = None
    products: str = ""
    use_default_products: bool = True
    product_catalog: list[StoreProduct] | None = None
    product_types: list[str] = Field(default_factory=list)
    marketing: str = ""
    use_store_marketing: bool = True
    branding_image_modes: dict[str, Literal["auto", "manual"]] = Field(default_factory=dict)
    use_auto_branding: bool = True
    branding_manual_fields: list[str] | None = None
    branding: StoreBranding | None = None
    marketing_channels: StoreMarketing | None = None


class StoreGeneration(BaseModel):
    enabled: bool
    platform: Literal["shopify", "web"]
    category: Literal["info", "nutra", "fisico"]
    format: Literal["vitrine", "checkout"]
    use_profile_info: bool = True
    manual_info: DadosUsuario | None = None
    store_info: StoreInfo | None = None


class InformacoesUsuario(DadosUsuario):
    processos_concluidos: dict[str, dict[str, bool]] = Field(default_factory=dict)
    documentos_procurados: dict[Literal["ssn", "ein"], bool] = Field(default_factory=dict)
    nome_conexao: str | None = None
    formato_conexao: Literal["vitrine", "checkout"] | None = None
    store_generation: StoreGeneration | None = None
    logins: Logins = Field(default_factory=Logins)


def conta_local(profile_id: str, request: Request) -> str:
    locais = {"localhost", "127.0.0.1", "::1"}
    if not request.client or request.client.host not in locais or request.url.hostname not in locais:
        raise HTTPException(403, "Acesse pelo painel local do Mac.")
    if not database.get_profile(profile_id):
        raise HTTPException(404, "Perfil não encontrado.")
    pasta = default_data_dir("macos").resolve()
    namespace = sha256(str(pasta).encode()).hexdigest()
    return f"{namespace}:{profile_id}"


@router.get("/api/profiles/{profile_id}/user-info")
def ler(profile_id: str, request: Request, response: Response) -> InformacoesUsuario:
    response.headers["Cache-Control"] = "no-store"
    dados = carregar(profile_id, request)
    if planos.da_conta(crm_identidade.pessoa_atual(request)) != "essencial":
        return dados
    if dados.logins.shopify:
        dados.logins.shopify.apps = None
    return InformacoesUsuario(logins=dados.logins)


def carregar(profile_id: str, request: Request) -> InformacoesUsuario:
    conta = conta_local(profile_id, request)
    try:
        dados = chaveiro.ler_segredo(SERVICO, conta, DESCRICAO)
        return InformacoesUsuario.model_validate_json(dados) if dados else InformacoesUsuario()
    except (chaveiro.SemChaveiro, ValidationError):
        raise HTTPException(503, "Não consegui ler as informações no Chaveiro do Mac.") from None


@router.put("/api/profiles/{profile_id}/user-info")
def gravar(profile_id: str, dados: InformacoesUsuario, request: Request) -> dict[str, bool]:
    conta = conta_local(profile_id, request)
    if planos.da_conta(crm_identidade.pessoa_atual(request)) == "essencial":
        anterior = carregar(profile_id, request)
        apps = anterior.logins.shopify.apps if anterior.logins.shopify else None
        if dados.logins.shopify or apps:
            dados.logins.shopify = dados.logins.shopify or ShopifyLogin()
            dados.logins.shopify.apps = apps
        anterior.logins = dados.logins
        dados = anterior
    return salvar(conta, dados)


def salvar(conta: str, dados: InformacoesUsuario) -> dict[str, bool]:
    try:
        chaveiro.gravar_segredo(SERVICO, conta, dados.model_dump_json(exclude_none=True), DESCRICAO)
    except chaveiro.SemChaveiro:
        raise HTTPException(503, "Não consegui salvar as informações no Chaveiro do Mac.") from None
    return {"ok": True}
