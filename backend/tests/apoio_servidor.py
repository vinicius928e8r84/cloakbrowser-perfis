from pathlib import Path

from backend import database as db

def criar_perfil_com_arquivos(client, arquivos: dict[str, bytes]) -> tuple[str, Path]:
    resposta = client.post("/api/profiles", json={"name": "Perfil de teste"})
    assert resposta.status_code == 201
    perfil = resposta.json()
    raiz = Path(perfil["user_data_dir"])
    escrever(raiz, arquivos)
    assert db.get_profile(perfil["id"])
    return perfil["id"], raiz


def escrever(raiz: Path, arquivos: dict[str, bytes]) -> None:
    for relativo, dados in arquivos.items():
        destino = raiz / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(dados)


def ler_arvore(raiz: Path) -> dict[str, bytes]:
    return {
        str(caminho.relative_to(raiz)): caminho.read_bytes()
        for caminho in sorted(raiz.rglob("*"))
        if caminho.is_file()
    }
