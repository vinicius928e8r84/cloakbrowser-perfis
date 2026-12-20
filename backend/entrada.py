from __future__ import annotations

import secrets
import subprocess
import sys

from . import chaveiro, servidor_config, versao_combinada
from . import database as db
from .mac_settings import mac_name, set_mac_name
from .settings_store import load_settings, save_settings

CHAVE_ESTADO = "entrada_estado"
CHAVE_PAPEL = "entrada_papel"
ADIADA = "adiada"
CONCLUIDA = "concluida"
SENHA = "comum/senha-restic"
RESERVA = "comum/senha-restic.reserva"
PERFIS = "perfis"

OUTRO_CRIANDO = (
    "Outro Mac está criando a senha do restic agora. Espere um instante e tente de novo."
)
SENHA_SUMIU = (
    "O servidor já tem perfis, mas não tem a senha do restic. Não vou criar uma senha nova, "
    "porque ela não abriria os perfis que já estão lá. Procure a folha de recuperação impressa."
)
SENHA_ILEGIVEL = "A senha do restic no servidor está vazia ou ilegível, então não mexi em nada."
SENHA_DIFERENTE = (
    "A senha do restic guardada neste Mac é diferente da que está no servidor. "
    "Não troquei nada, para não perder o acesso aos perfis."
)
SEM_SENHA_NESTE_MAC = "Este Mac ainda não tem a senha do restic. Conclua o passo da senha antes."
DESLIGADO = "O compartilhamento está desligado neste Mac."
FOLHA_SO_EM_CONFIGURACOES = (
    "A entrada já terminou. Imprima a folha em Configurações › Compartilhamento, com a senha do Mac."
)
JA_CONCLUIDA = "A entrada deste Mac já terminou; não dá para adiá-la."


class ErroDeEntrada(RuntimeError):
    pass


def estado_guardado(guardado: dict) -> str | None:
    valor = guardado.get(CHAVE_ESTADO)
    return valor if valor in (ADIADA, CONCLUIDA) else None


def gravar_estado(valor: str) -> None:
    guardado = load_settings()
    guardado[CHAVE_ESTADO] = valor
    save_settings(guardado)


def adiar() -> dict:
    if estado_guardado(load_settings()) == CONCLUIDA:
        raise ErroDeEntrada(JA_CONCLUIDA)
    gravar_estado(ADIADA)
    return situacao()


def filevault() -> str:
    if sys.platform != "darwin":
        return "desconhecido"
    try:
        feito = subprocess.run(
            ["fdesetup", "status"], capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return "desconhecido"
    saida = feito.stdout.lower()
    if "filevault is on" in saida:
        return "ligado"
    if "filevault is off" in saida:
        return "desligado"
    return "desconhecido"


def senha_neste_mac() -> bool:
    try:
        return chaveiro.ler_senha() is not None
    except chaveiro.SemChaveiro:
        return False


def situacao() -> dict:
    guardado = load_settings()
    ligado = versao_combinada.ligado(guardado)
    estado = estado_guardado(guardado)
    base = {
        "ligado": ligado,
        "estado": estado,
        "abrir_sozinho": False,
        "faixa": False,
        "nome_do_mac": mac_name(guardado),
        "filevault": None,
        "senha_neste_mac": False,
        "papel": guardado.get(CHAVE_PAPEL),
    }
    if not ligado:
        return base
    return {
        **base,
        "abrir_sozinho": estado is None,
        "faixa": estado == ADIADA,
        "filevault": filevault(),
        "senha_neste_mac": senha_neste_mac(),
    }


def gravar_nome(nome: str) -> str:
    guardado = load_settings()
    set_mac_name(guardado, nome)
    save_settings(guardado)
    return mac_name(guardado)


def _senha_do_servidor(pasta) -> str | None:
    dados = pasta.ler_registro(SENHA)
    if dados is None:
        return None
    texto = dados.decode("utf-8", errors="replace").strip()
    if not texto:
        raise ErroDeEntrada(SENHA_ILEGIVEL)
    return texto


def _guardar_papel(papel: str) -> None:
    guardado = load_settings()
    guardado[CHAVE_PAPEL] = papel
    save_settings(guardado)


def _ler_do_chaveiro() -> str | None:
    try:
        return chaveiro.ler_senha()
    except chaveiro.SemChaveiro as erro:
        raise ErroDeEntrada(str(erro)) from erro


def _gravar_no_chaveiro(senha: str) -> None:
    try:
        chaveiro.gravar_senha(senha)
    except chaveiro.SemChaveiro as erro:
        raise ErroDeEntrada(str(erro)) from erro


def juntar_senha(pasta) -> dict:
    local = _ler_do_chaveiro()
    do_servidor = _senha_do_servidor(pasta)
    if do_servidor is not None:
        return _entrar_com_a_do_servidor(local, do_servidor)
    if pasta.existe(PERFIS):
        raise ErroDeEntrada(SENHA_SUMIU)
    return _criar_a_senha(pasta, local)


def _entrar_com_a_do_servidor(local: str | None, do_servidor: str) -> dict:
    if local is None:
        _gravar_no_chaveiro(do_servidor)
        _guardar_papel("outro")
    elif local != do_servidor:
        raise ErroDeEntrada(SENHA_DIFERENTE)
    papel = load_settings().get(CHAVE_PAPEL) or "outro"
    return {"papel": papel}


def _criar_a_senha(pasta, local: str | None) -> dict:
    reservou = pasta.reservar(RESERVA)
    if not reservou and local is None:
        raise ErroDeEntrada(OUTRO_CRIANDO)
    senha = local or secrets.token_urlsafe(32)
    try:
        if local is None:
            _gravar_no_chaveiro(senha)
        if _senha_do_servidor(pasta) is None:
            pasta.gravar_registro(SENHA, senha.encode("utf-8"))
    except BaseException:
        if reservou and local is None:
            pasta.liberar_reserva(RESERVA)
        raise
    _guardar_papel("primeiro")
    return {"papel": "primeiro"}


def folha() -> dict:
    senha = _ler_do_chaveiro()
    if senha is None:
        raise ErroDeEntrada(SEM_SENHA_NESTE_MAC)
    atual = servidor_config.ler(load_settings())
    return {
        "senha_do_restic": senha,
        "endereco": atual["endereco"],
        "conta": atual["conta"],
    }


def folha_do_assistente() -> dict:
    if estado_guardado(load_settings()) == CONCLUIDA:
        raise ErroDeEntrada(FOLHA_SO_EM_CONFIGURACOES)
    return folha()


def concluir() -> dict:
    if not versao_combinada.ligado():
        raise ErroDeEntrada(DESLIGADO)
    if not senha_neste_mac():
        raise ErroDeEntrada(SEM_SENHA_NESTE_MAC)
    gravar_estado(CONCLUIDA)
    return situacao()


def resumo(servidor_responde: bool, perfis_subindo: int = 0) -> dict:
    guardado = load_settings()
    atual = servidor_config.ler(guardado)
    perfis = [p for p in db.list_profiles() if not p.get("archived_at")]
    return {
        "nome_do_mac": mac_name(guardado),
        "servidor": {
            "endereco": atual["endereco"],
            "conta": atual["conta"],
            "conectado": servidor_responde,
        },
        "versao": versao_combinada.conferir(),
        "perfis_neste_mac": len(perfis),
        "perfis_subindo": perfis_subindo,
        "perfis_do_outro_mac": 0,
    }
