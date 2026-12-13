from .crm_erros import Invalido, Proibido

ACESSOS_DE_GRUPO = """SELECT a.profile_id,a.nivel FROM personal_group_access a
    JOIN team_members m ON m.equipe_id=a.equipe_id WHERE m.pessoa_id=?"""


def recebidos(conn, pessoa_id):
    return {r[0] for r in conn.execute(ACESSOS_DE_GRUPO, (pessoa_id,))}


def dono(conn, perfil):
    linha = conn.execute("SELECT pessoa_id FROM personal_profiles WHERE profile_id=?", (perfil,)).fetchone()
    return linha[0] if linha else None


def privado(perfil):
    from . import database
    with database.get_db() as conn:
        return dono(conn, perfil) is not None


def colocar(conn, perfil, pessoa_id):
    conn.execute("DELETE FROM profile_groups WHERE profile_id=?", (perfil,))
    conn.execute("INSERT INTO personal_profiles(profile_id,pessoa_id) VALUES (?,?) ON CONFLICT DO NOTHING",
                 (perfil, pessoa_id))


def preparar_gravacao(conn, dados, pessoa_id):
    for pid, grupo in list(dados.membership.items()):
        titular = dono(conn, pid)
        if titular and titular != pessoa_id:
            raise Proibido("Somente o titular pode mover este perfil.")
        if not grupo:
            if dados.subdivisionMembership.get(pid):
                raise Invalido("Perfis sem grupo não têm subdivisão.")
            if not titular:
                tem_catalogo = conn.execute("SELECT 1 FROM sqlite_master WHERE name='catalogo_local'").fetchone()
                if tem_catalogo and conn.execute("SELECT 1 FROM catalogo_local WHERE profile_id=? AND revisao IS NOT NULL", (pid,)).fetchone():
                    raise Invalido("Este perfil já foi publicado no catálogo comum. Crie um perfil pessoal para usar a pasta privada.")
                if not conn.execute("SELECT 1 FROM profiles WHERE id=?", (pid,)).fetchone():
                    raise Invalido("Perfil indisponível.")
                colocar(conn, pid, pessoa_id)
            del dados.membership[pid]
            dados.subdivisionMembership.pop(pid, None)
        elif titular:
            conn.execute("DELETE FROM personal_profiles WHERE profile_id=?", (pid,))
