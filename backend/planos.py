from .crm_erros import Conflito


LIMITES = {
    "essencial": {"perfis": 25, "pessoas": None, "conexoes": None, "operacoes": None},
    "plus": {"perfis": 100, "pessoas": 5, "conexoes": 50, "operacoes": 20},
    "pro": {"perfis": None, "pessoas": None, "conexoes": None, "operacoes": None},
}


def da_conta(pessoa):
    papel = pessoa.get("papel")
    if pessoa.get("virtual") or papel in ("fundador", "admin"):
        return "pro"
    return "plus" if papel == "plus" else "essencial"


def contar_perfis(conn, pessoa_id):
    return conn.execute("""
        SELECT count(*) FROM profiles p LEFT JOIN personal_profiles pp ON pp.profile_id=p.id
        WHERE pp.pessoa_id=? OR (pp.pessoa_id IS NULL AND p.owner_person_id=?)
    """, (pessoa_id, pessoa_id)).fetchone()[0]


def conferir_cota(plano, recurso, total):
    limite = LIMITES[plano][recurso]
    if limite is not None and total >= limite:
        raise Conflito(f"Você atingiu o limite de {limite} {recurso} do seu plano. Libere uma vaga para adicionar outro.")


def conferir_equipe(conn, equipe_id, pessoa_id, delegando_plus=False):
    gestores = {r[0] for r in conn.execute("""
        SELECT m.pessoa_id FROM team_members m JOIN people p ON p.id=m.pessoa_id
        WHERE m.equipe_id=? AND m.papel='dono' AND m.raiz=1 AND p.papel='plus'
    """, (equipe_id,))}
    if delegando_plus:
        gestores.add(pessoa_id)
    elif pessoa_id and conn.execute("SELECT 1 FROM team_members WHERE equipe_id=? AND pessoa_id=?", (equipe_id, pessoa_id)).fetchone():
        return
    for gestor in gestores:
        grupos = {equipe_id} | {r[0] for r in conn.execute("""
            SELECT equipe_id FROM team_members WHERE pessoa_id=? AND raiz=1 AND papel='dono'
        """, (gestor,))}
        marcadores = ",".join("?" for _ in grupos)
        membros = {r[0] for r in conn.execute(
            f"SELECT pessoa_id FROM team_members WHERE equipe_id IN ({marcadores})", tuple(grupos)
        )}
        pendentes = {r[0] for r in conn.execute(f"""
            SELECT p.id FROM convites_de_grupo g JOIN convites_privilegiados c ON g.codigo=c.codigo
            JOIN people p ON p.email=c.email WHERE g.equipe_id IN ({marcadores})
        """, tuple(grupos))}
        total = len(membros | pendentes | {gestor, pessoa_id})
        if total > LIMITES["plus"]["pessoas"]:
            raise Conflito("O Plus permite até 5 pessoas somando seus grupos gerenciados, incluindo sua conta e convites pendentes.")
