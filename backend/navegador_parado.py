import os

from .settings_store import load_settings

VARIAVEL_ATUALIZACAO = "CLOAKBROWSER_AUTO_UPDATE"
VARIAVEL_VERSAO = "CLOAKBROWSER_VERSION"
CHAVE_FIXA = "--use-mock-keychain"
CHAVE_FIXADA = "navegador_fixado"
CANAL = "stable"


def desligar_atualizacao() -> None:
    os.environ[VARIAVEL_ATUALIZACAO] = "false"
    fixada = load_settings().get(CHAVE_FIXADA)
    if isinstance(fixada, str) and fixada:
        os.environ.setdefault(VARIAVEL_VERSAO, fixada)
