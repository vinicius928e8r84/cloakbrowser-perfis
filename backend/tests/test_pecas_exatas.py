from pathlib import Path

from packaging.requirements import Requirement

RAIZ = Path(__file__).resolve().parents[2]

INSTALADAS_HOJE = {
    "fastapi": "0.165.0",
    "uvicorn": "0.54.0",
    "pydantic": "2.14.4",
    "cloakbrowser": "0.7.3",
    "playwright": "1.65.2",
    "httpx": "0.28.1",
    "pywebview": "6.2.1",
}


def _pecas() -> list[Requirement]:
    texto = (RAIZ / "backend" / "requirements.txt").read_text()
    return [
        Requirement(linha)
        for linha in texto.splitlines()
        if linha.strip() and not linha.startswith("#")
    ]


def test_toda_peca_do_backend_esta_em_versao_exata():
    for peca in _pecas():
        operadores = {item.operator for item in peca.specifier}
        assert operadores == {"=="}, peca.name


def test_versoes_exatas_sao_as_que_estavam_em_uso():
    exatas = {
        peca.name: next(iter(peca.specifier)).version
        for peca in _pecas()
        if peca.name in INSTALADAS_HOJE
    }
    assert exatas == INSTALADAS_HOJE


def test_playwright_esta_nas_pecas_do_backend():
    assert "playwright" in {peca.name for peca in _pecas()}
