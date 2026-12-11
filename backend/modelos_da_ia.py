from __future__ import annotations

from . import chave_da_ia, chaveiro, settings_store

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
IMAGEM = ("gpt-image-2.6-flare", "gpt-image-2.6-sunburst")
TEXTO = tuple(modelo for modelo in CATALOGO if modelo not in IMAGEM)
PERFIL = tuple(modelo for modelo in TEXTO if modelo != "deepseek-v4-pro")

FUNCOES = {
    "aquecimento": ("Análise para aquecimento", TEXTO),
    "respostas": ("Respostas do assistente", TEXTO),
    "imagem": ("Geração de imagem", IMAGEM),
    "perfil": ("Assistente dentro do perfil", PERFIL),
}


def escolhas(settings: dict | None = None) -> dict:
    dados = (settings if settings is not None else settings_store.load_settings()).get("modelos_ia", {})
    dados = dados if isinstance(dados, dict) else {}
    resultado = {}
    for funcao, (_, permitidos) in FUNCOES.items():
        modelo = dados.get(funcao)
        resultado[funcao] = modelo if modelo in permitidos else PADRAO if funcao == "aquecimento" else None
    return resultado


def chave_do_provedor(provedor: str) -> str | None:
    if provedor == "claude":
        return chave_da_ia.obter()
    try:
        return chaveiro.ler_segredo(SERVICO_DAS_APIS, provedor, "a chave de API")
    except chaveiro.SemChaveiro:
        return None
