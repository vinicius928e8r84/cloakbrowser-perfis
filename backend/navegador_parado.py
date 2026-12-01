import os

VARIAVEL_ATUALIZACAO = "CLOAKBROWSER_AUTO_UPDATE"
CHAVE_FIXA = "--use-mock-keychain"
CANAL = "stable"


def desligar_atualizacao() -> None:
    os.environ[VARIAVEL_ATUALIZACAO] = "false"
