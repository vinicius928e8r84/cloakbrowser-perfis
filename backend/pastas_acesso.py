from fastapi import HTTPException, WebSocketException
from starlette.requests import HTTPConnection

from . import pasta_pessoal, acesso_perfis, crm_identidade, database


def conferir_perfis(conexao: HTTPConnection, ids, nivel="ver"):
    pessoa = crm_identidade.pessoa_atual(conexao)
    with database.get_db() as conn:
        if acesso_perfis.e_admin(pessoa):
            ids = [pid for pid in ids if conn.execute("SELECT 1 FROM personal_profiles WHERE profile_id=?", (pid,)).fetchone()]
        permitido = all(acesso_perfis.pode_ver_perfil(conn, pessoa, pid, nivel) for pid in ids)
    if not permitido:
        if conexao.scope["type"] == "websocket":
            raise WebSocketException(1008)
        raise HTTPException(403, "Você não tem acesso a este perfil.")


def conferir_rota(conexao: HTTPConnection):
    pid = conexao.path_params.get("profile_id") or conexao.path_params.get("perfil_id")
    if pid:
        leitura = conexao.scope.get("method") in ("GET", "HEAD")
        conferir_perfis(conexao, [pid], "ver" if leitura else "usar")


def visiveis(conexao: HTTPConnection, perfis):
    pessoa = crm_identidade.pessoa_atual(conexao)
    with database.get_db() as conn:
        if acesso_perfis.e_admin(pessoa):
            ocultos = {r[0] for r in conn.execute("""SELECT pp.profile_id FROM personal_profiles pp
                WHERE pp.pessoa_id<>? AND NOT EXISTS (SELECT 1 FROM profile_access a
                WHERE a.profile_id=pp.profile_id AND a.pessoa_id=?)""", (pessoa["id"], pessoa["id"]))}
            ocultos -= pasta_pessoal.recebidos(conn, pessoa["id"])
            return [p for p in perfis if p["id"] not in ocultos]
        ids = acesso_perfis.contexto(conn, pessoa)["visiveis"]
    return [p for p in perfis if p["id"] in ids]
