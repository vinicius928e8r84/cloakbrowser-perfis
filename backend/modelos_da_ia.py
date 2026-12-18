from __future__ import annotations

from . import chave_da_ia, chaveiro, settings_store, venice

SERVICO_DAS_APIS = "CloakBrowser Manager: chaves de API"
PADRAO = "claude-haiku-5-5"

CATALOGO = {
    PADRAO: ("claude", "Claude Haiku 5.5"),
    "claude-sonnet-5-5": ("claude", "Claude Sonnet 5.5"),
    "claude-opus-5-5": ("claude", "Claude Opus 5.5"),
    "gpt-5.4-mini": ("openai", "GPT-5.4 mini"),
    "gpt-5.4": ("openai", "GPT-5.4"),
    "deepseek-flash": ("deepseek", "DeepSeek Flash"),
    "deepseek-v4-pro": ("deepseek", "DeepSeek V4 Pro"),
    "gpt-image-2.6-flare": ("openai", "GPT Image 2.6 Flare"),
    "gpt-image-2.6-sunburst": ("openai", "GPT Image 2.6 Sunburst"),
}
PROVEDORES = {"venice": "Venice AI", "openai": "OpenAI", "deepseek": "DeepSeek", "claude": "Anthropic"}
IMAGEM = ("gpt-image-2.6-flare", "gpt-image-2.6-sunburst")
TEXTO = tuple(modelo for modelo in CATALOGO if modelo not in IMAGEM)

FUNCOES = {
    "agente": ("Cérebro", TEXTO, "text"),
    "aquecimento": ("Aquecimento", TEXTO, "text"),
    "respostas": ("Copys", TEXTO, "text"),
    "imagem": ("Imagem", IMAGEM, "image"),
    "video": ("Vídeo", (), "video"),
    "arquivos": ("Arquivos", TEXTO, "text"),
}


def destino(modelo: str) -> tuple[str, str]:
    id_venice = venice.modelo_da_api(modelo)
    if id_venice:
        return "venice", id_venice
    return CATALOGO[modelo][0], modelo


def escolhas(settings: dict | None = None) -> dict:
    dados = (settings if settings is not None else settings_store.load_settings()).get("modelos_ia", {})
    dados = dados if isinstance(dados, dict) else {}
    resultado = {}
    for funcao, (_, permitidos, tipo_venice) in FUNCOES.items():
        modelo = dados.get(funcao)
        aceito = modelo in permitidos or (tipo_venice and venice.modelo_da_api(modelo) is not None)
        resultado[funcao] = modelo if aceito else PADRAO if funcao == "aquecimento" else None
    return resultado


def chave_do_provedor(provedor: str) -> str | None:
    if provedor == "claude":
        return chave_da_ia.obter()
    try:
        return chaveiro.ler_segredo(SERVICO_DAS_APIS, provedor, "a chave de API")
    except chaveiro.SemChaveiro:
        return None
