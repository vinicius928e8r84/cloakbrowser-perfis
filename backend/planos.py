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
    gerenciamento_plus = delegando_plus or conn.execute("""
        SELECT 1 FROM team_members m JOIN people p ON p.id=m.pessoa_id
        WHERE m.equipe_id=? AND m.papel='dono' AND m.raiz=1 AND p.papel='plus'
    """, (equipe_id,)).fetchone()
    if not gerenciamento_plus:
        return
    total, vinculado = conn.execute("""
        SELECT count(*), coalesce(max(pessoa_id=?), 0) FROM team_members WHERE equipe_id=?
    """, (pessoa_id, equipe_id)).fetchone()
    if total + (not vinculado) > LIMITES["plus"]["pessoas"]:
        raise Conflito("O plano Plus permite até 5 pessoas por equipe, incluindo quem gerencia.")
