from __future__ import annotations

import zoneinfo
from pathlib import Path


def pais_do_idioma(locale: str | None) -> str | None:
    partes = (locale or "").replace("_", "-").split("-")
    regiao = partes[-1] if len(partes) > 1 else ""
    return regiao.upper() if len(regiao) == 2 and regiao.isalpha() else None


def _tabela_de_fusos() -> dict[str, str]:
    for pasta in zoneinfo.TZPATH:
        arquivo = Path(pasta) / "zone.tab"
        try:
            linhas = arquivo.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        tabela = {}
        for linha in linhas:
            campos = linha.split("\t")
            if not linha.startswith("#") and len(campos) >= 3:
                tabela[campos[2]] = campos[0]
        return tabela
    return {}


def pais_do_fuso(fuso: str | None) -> str | None:
    return _tabela_de_fusos().get(fuso or "")


def conferir(perfil: dict, saida: dict) -> str | None:
    pais = (saida.get("country") or "").upper()
    if not pais:
        return "Não consegui descobrir por qual país o proxy sai, então o perfil não foi aquecido."
    do_idioma = pais_do_idioma(perfil.get("locale"))
    if do_idioma and do_idioma != pais:
        return (
            f"O proxy sai pelo país {pais}, mas o idioma do perfil ({perfil['locale']}) é do país {do_idioma}. "
            "O perfil não foi aquecido. Acerte o proxy ou o idioma do perfil e tente de novo."
        )
    fuso = perfil.get("timezone")
    do_fuso = pais_do_fuso(fuso)
    if fuso and do_fuso and do_fuso != pais:
        return (
            f"O proxy sai pelo país {pais}, mas o fuso do perfil ({fuso}) é do país {do_fuso}. "
            "O perfil não foi aquecido. Acerte o proxy ou o fuso do perfil e tente de novo."
        )
    return None
