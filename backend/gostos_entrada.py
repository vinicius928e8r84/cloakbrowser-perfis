from __future__ import annotations

import re
from urllib.parse import urlsplit

from . import historico_do_perfil

MAXIMO_DAS_NOTAS = 1000
MAXIMO_DO_TITULO = 100
MAXIMO_DA_ETIQUETA = 40
MAXIMO_DE_ETIQUETAS = 20
ENDERECO = re.compile(r"(?:[a-z][a-z0-9+.\-]*://|www\.)\S+", re.IGNORECASE)
EMAIL = re.compile(r"\S+@\S+\.\S+")
NUMERO_LONGO = re.compile(r"\d(?:[ .\-/]?\d){10,}")
SENSIVEL = re.compile(
    r"senha|password|passwd|palavra[ -]?passe|pass(?![aeiouáéíóúâêôãõ])|pw|logi?n|logon|\bsign[ -]?in\b|usu[aá]rio|"
    r"\buser\w*|\busr\b|acesso(?!r)|"
    r"cookie|token|secret|segredo|api[ _-]?key|chave|credencia|cart[aã]o|\bcard\b|cr[eé]dito|d[eé]bito|\biban\b|"
    r"\bpix\b|\bpin\b|\bcvv\b|\bcpf\b|\bcnpj\b|2fa|\botp\b|\bseed\b|\bproxy\b",
    re.IGNORECASE,
)
BANCARIO = re.compile(
    r"\b(?:ag[eê]ncia|ag|conta(?:[ -]corrente)?|cc|c/c|poupan[cç]a|banco|bco|op)\b\.?\s*(?:n[º°o.]\s*)?:?\s*\d|"
    r"\b\d{3,}-[\dx]\b|(?-i:\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,})|"
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
ANOS = r"(?:19|20)\d\d[-.\s](?:19|20)\d\d\b"
FORMATOS_DE_TELEFONE = {
    "ddd_entre_parenteses": r"\(\s*\d{2,3}\s*\)\s*\d{4,5}[-.\s]?\d{4}",
    "numero_partido_que_nao_e_faixa_de_anos": rf"\b(?!{ANOS})\d{{4,5}}[-.\s]\d{{4}}\b",
    "celular_sem_ddd": r"\b9\d{8}\b",
    "ddd_com_fixo_ou_celular": r"\b\d{2}[-.\s]?9?\d{8}\b",
    "numero_depois_de_tel_fone_ou_whatsapp": r"\b(?:tel|telefone|fone|celular|cel|whats\w*|zap|wpp)\b.*\d(?:[\s.-]?\d){3,}",
}
TELEFONES = [re.compile(formato, re.IGNORECASE) for formato in FORMATOS_DE_TELEFONE.values()]
SIGLA_COM_NUMERO = re.compile(r"[A-Z]{2,}-\d{1,2}|(?i:covid-?19|sars-cov-2)")
SO_O_SITE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$", re.IGNORECASE)
PARECE_SENHA = re.compile(r"(?=.*[A-Za-z])(?=.*(?:\d|[!@#$%&*+=?^~]))\S{6,}")
JUNTO_COM_SEPARADOR = re.compile(r"^[^\s:/|;]+[:/|;][^\s:/|;]+$")
PAR_SEPARADO = re.compile(r"^(\S+)\s+[:/|;]\s+(\S+)$")
ROTULO_E_PAR = re.compile(r"^([^\s:]+)\s*:\s*(\S+)\s+(\S+)$")
TAMANHO_DO_LONGO = 20


def _so_o_site(achado: re.Match) -> str:
    texto = achado.group(0)
    partes = urlsplit(texto if "://" in texto else f"//{texto}")
    return (partes.hostname or "").removeprefix("www.")


def _suspeita(linha: str) -> bool:
    if any(p.search(linha) for p in (SENSIVEL, EMAIL, NUMERO_LONGO, BANCARIO, *TELEFONES)):
        return True
    reduzida = " ".join(ENDERECO.sub(_so_o_site, linha).split())
    pedacos = [p.strip(".,;!?()[]\"'") for p in reduzida.split()]
    pedacos = [p for p in pedacos if not SO_O_SITE.match(p)]
    if any(len(p) >= TAMANHO_DO_LONGO or _parece_senha(p) for p in pedacos):
        return True
    if JUNTO_COM_SEPARADOR.match(reduzida):
        return True
    par = PAR_SEPARADO.match(reduzida) or ROTULO_E_PAR.match(reduzida)
    return bool(par) and any(re.search(r"[^\w-]|\d", lado.strip(".,;!?")) for lado in par.groups())


def _parece_senha(pedaco: str) -> bool:
    return bool(PARECE_SENHA.fullmatch(pedaco)) and not SIGLA_COM_NUMERO.fullmatch(pedaco)


def limpar(texto: str | None, maximo: int) -> str:
    linhas = [linha for linha in (texto or "").splitlines() if not _suspeita(linha)]
    junto = ENDERECO.sub(_so_o_site, " ".join(linhas))
    return " ".join(junto.split())[:maximo]


def montar(perfil: dict, sites: list[dict] | None = None) -> dict:
    achados = historico_do_perfil.sites_visitados(perfil["id"]) if sites is None else sites
    etiquetas = [limpar(t.get("tag"), MAXIMO_DA_ETIQUETA) for t in perfil.get("tags") or []]
    return {
        "nome": limpar(perfil.get("name"), MAXIMO_DA_ETIQUETA * 2),
        "notas": limpar(perfil.get("notes"), MAXIMO_DAS_NOTAS),
        "etiquetas": [e for e in etiquetas if e][:MAXIMO_DE_ETIQUETAS],
        "sites": [
            {"site": s["site"], "titulo": limpar(s.get("titulo"), MAXIMO_DO_TITULO)}
            for s in achados
        ],
    }
