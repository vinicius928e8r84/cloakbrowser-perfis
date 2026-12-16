from __future__ import annotations

from typing import Literal

from . import amigos, pasta_pessoal

from fastapi import APIRouter, Body, Depends

from . import acesso_perfis, crm_erros, crm_identidade, database, equipes, pessoas

router = APIRouter()


def conferir_atribuicao(ator: dict, papel: str) -> None:
    if papel == "fundador" and (ator.get("virtual") or ator["papel"] != "fundador"):
        raise crm_erros.Proibido("Somente Admin pode atribuir esse papel.")
    if papel == "admin" and ator.get("virtual"):
        raise crm_erros.Proibido("Entre com sua conta para criar administradores.")


def proteger_conta(ator: dict, alvo: dict) -> None:
    if alvo["papel"] == "fundador" or (
        alvo["papel"] == "admin" and (ator.get("virtual") or ator["papel"] != "fundador")
    ):
        raise crm_erros.Proibido("Seu papel não permite alterar esta conta.")



@router.get("/api/pessoas")
def listar_pessoas(
    equipe_id: str | None = None,
    papel: str | None = None,
    ativo: bool | None = None,
    busca: str | None = None,
    escopo: Literal["amigos", "membros"] | None = None,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with database.get_db() as conn:
        itens = pessoas.listar(conn, equipe_id, papel, ativo, busca)
        if escopo == "amigos":
            aceitos = amigos.ids_aceitos(conn, pessoa["id"]) if not pessoa.get("virtual") else set()
            itens = [item for item in itens if item["id"] in aceitos]
        if escopo == "membros" and not acesso_perfis.e_admin(pessoa):
            pastas = acesso_perfis.pastas_da_pessoa(conn, pessoa["id"])
            membros_visiveis = {r[0] for r in conn.execute("""
                SELECT DISTINCT m.pessoa_id, t.nome, s.subdivisao
                FROM team_members m JOIN teams t ON t.id = m.equipe_id
                LEFT JOIN team_member_subdivisions s ON s.equipe_id=m.equipe_id AND s.pessoa_id=m.pessoa_id
            """) if r["nome"] in pastas and (None in pastas[r["nome"]] or r["subdivisao"] in pastas[r["nome"]])}
            itens = [item for item in itens if item["id"] in membros_visiveis]
        elif escopo == "membros":
            vinculados = {r[0] for r in conn.execute("SELECT DISTINCT pessoa_id FROM team_members")}
            itens = [item for item in itens if item["id"] in vinculados]
        for item in itens:
            item["equipes"] = equipes.equipes_da_pessoa(conn, item["id"])
    return {"itens": itens, "proximo": None}


@router.post("/api/pessoas", status_code=201)
def criar_pessoa(
    dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin_de_contas(pessoa)
        with database.get_db() as conn:
            conferir_atribuicao(pessoa, dados.get("papel") or "operador")
            reservado = conn.execute("SELECT papel FROM convites_privilegiados WHERE email=?", (pessoas.normalizar_email(dados.get("email")),)).fetchone()
            if reservado:
                proteger_conta(pessoa, dict(reservado))
            return pessoas.criar(
                conn,
                dados.get("nome"),
                dados.get("email"),
                dados.get("papel") or "operador",
                dados.get("senha"),
                bool(dados.get("deve_trocar_senha")),
            )


@router.post("/api/pessoas/importar")
def importar_pessoas(
    dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin_de_contas(pessoa)
        itens = dados.get("pessoas")
        if not isinstance(itens, list):
            raise crm_erros.Invalido("Envie a lista de pessoas em 'pessoas'.")
        with database.get_db() as conn:
            return pessoas.importar(conn, itens, bool(dados.get("simular", True)))


@router.get("/api/pessoas/{pessoa_id}")
def obter_pessoa(pessoa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            cadastro = pessoas.obter(conn, pessoa_id)
            cadastro["equipes"] = equipes.equipes_da_pessoa(conn, pessoa_id)
    return cadastro


@router.put("/api/pessoas/{pessoa_id}")
def atualizar_pessoa(
    pessoa_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        proprio = pessoa.get("id") == pessoa_id and not pessoa.get("virtual")
        if not acesso_perfis.e_admin(pessoa):
            if not proprio:
                raise crm_erros.Proibido("Só um administrador pode editar outra pessoa.")
            proibidos = {"papel", "ativo"} & set(dados)
            if proibidos:
                raise crm_erros.Proibido("Você não pode mudar o seu próprio papel ou situação.")
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            alvo = pessoas.obter(conn, pessoa_id)
            if proprio:
                if dados.get("papel", alvo["papel"]) != alvo["papel"] or dados.get("ativo", alvo["ativo"]) != alvo["ativo"]:
                    raise crm_erros.Proibido("Você não pode alterar seu próprio papel ou situação.")
            else:
                proteger_conta(pessoa, alvo)
                if "papel" in dados and dados["papel"] != alvo["papel"]:
                    acesso_perfis.exigir_admin_de_contas(pessoa)
                    conferir_atribuicao(pessoa, dados["papel"])
            return pessoas.atualizar(
                conn, pessoa_id, dados.get("nome"), dados.get("papel"), dados.get("ativo")
            )


@router.delete("/api/pessoas/{pessoa_id}")
def desativar_pessoa(pessoa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            proteger_conta(pessoa, pessoas.obter(conn, pessoa_id))
            return pessoas.desativar(conn, pessoa_id)


@router.post("/api/pessoas/{pessoa_id}/senha")
def definir_senha(
    pessoa_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            proteger_conta(pessoa, pessoas.obter(conn, pessoa_id))
            return pessoas.definir_senha(conn, pessoa_id, dados.get("senha") or "")


@router.get("/api/equipes")
def listar_equipes(pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with database.get_db() as conn:
        return {"itens": equipes.listar(conn)}


@router.post("/api/equipes", status_code=201)
def criar_equipe(
    dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            return equipes.criar(conn, dados.get("nome"), dados.get("descricao"), primeira=dados.get("subdivisao", "Principal"))


@router.put("/api/equipes/{equipe_id}")
def atualizar_equipe(
    equipe_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            return equipes.atualizar(conn, equipe_id, dados.get("nome"), dados.get("descricao"))


@router.delete("/api/equipes/{equipe_id}")
def remover_equipe(equipe_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            for membro in conn.execute("SELECT p.* FROM team_members m JOIN people p ON m.pessoa_id=p.id WHERE m.equipe_id=?", (equipe_id,)):
                proteger_conta(pessoa, dict(membro))
            equipes.remover(conn, equipe_id)
    return {"ok": True}


@router.get("/api/equipes/{equipe_id}/membros")
def listar_membros(equipe_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            equipes.obter(conn, equipe_id)
            return {"itens": equipes.membros(conn, equipe_id)}


@router.post("/api/equipes/{equipe_id}/membros", status_code=201)
def adicionar_membro(
    equipe_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            if pessoa["papel"] != "fundador" and (
                equipe_id not in acesso_perfis.grupos_para_convite(conn, pessoa) or dados.get("papel", "membro") != "membro"
            ):
                raise crm_erros.Proibido("Associe membros somente às equipes que você gerencia.")
            alvo = pessoas.obter(conn, dados.get("pessoa_id") or "")
            amigos.exigir_amizade(conn, pessoa, alvo["id"], permite_proprio=True)
            if dados.get("papel") == "dono":
                proteger_conta(pessoa, alvo)
            return equipes.adicionar_membro(
                conn, equipe_id, dados.get("pessoa_id") or "", dados.get("papel") or "membro"
            )


@router.delete("/api/equipes/{equipe_id}/membros/{pessoa_id}")
def remover_membro(
    equipe_id: str, pessoa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
            proteger_conta(pessoa, pessoas.obter(conn, pessoa_id))
            equipes.remover_membro(conn, equipe_id, pessoa_id)
    return {"ok": True}


@router.patch("/api/profiles/{profile_id}/dono")
def definir_dono(
    profile_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            titular = pasta_pessoal.dono(conn, profile_id)
            if titular and titular != pessoa["id"]:
                raise crm_erros.Proibido("Somente o titular pode transferir a pasta pessoal.")
            nivel = acesso_perfis.nivel_no_perfil(conn, pessoa, profile_id)
            if nivel is None or nivel < acesso_perfis.NIVEIS["administrar"]:
                raise crm_erros.Proibido("Só quem administra o perfil pode trocar o dono.")
            acesso_perfis.definir_dono(conn, profile_id, dados.get("owner_person_id"))
            return {
                "profile_id": profile_id,
                "owner_person_id": dados.get("owner_person_id"),
            }


@router.get("/api/profiles/{profile_id}/acesso")
def listar_acesso(profile_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            nivel = acesso_perfis.nivel_no_perfil(conn, pessoa, profile_id)
            if nivel is None or nivel < acesso_perfis.NIVEIS["administrar"]:
                raise crm_erros.Proibido("Só quem administra o perfil vê a lista de acesso.")
            return {"itens": acesso_perfis.listar_acesso(conn, profile_id), "grupos": _acessos_grupos(conn,profile_id)}


@router.post("/api/profiles/{profile_id}/acesso", status_code=201)
def liberar_perfil(
    profile_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            nivel = acesso_perfis.nivel_no_perfil(conn, pessoa, profile_id)
            if nivel is None or nivel < acesso_perfis.NIVEIS["administrar"]:
                raise crm_erros.Proibido("Só quem administra o perfil pode liberar acesso.")
            amigos.exigir_amizade(conn, pessoa, dados.get("pessoa_id"))
            acesso_perfis.liberar(
                conn, profile_id, dados.get("pessoa_id") or "", dados.get("nivel") or "ver"
            )
            return {"itens": acesso_perfis.listar_acesso(conn, profile_id), "grupos": _acessos_grupos(conn,profile_id)}


@router.delete("/api/profiles/{profile_id}/acesso/{pessoa_id}")
def remover_acesso(
    profile_id: str, pessoa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            nivel = acesso_perfis.nivel_no_perfil(conn, pessoa, profile_id)
            if nivel is None or nivel < acesso_perfis.NIVEIS["administrar"]:
                raise crm_erros.Proibido("Só quem administra o perfil pode tirar acesso.")
            acesso_perfis.remover_acesso(conn, profile_id, pessoa_id)
    return {"ok": True}


@router.post("/api/convidados/excluir-cadastro")
def excluir_cadastro_convidado(dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        email = pessoas.normalizar_email(dados.get("email"))
        with database.get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            convite = conn.execute("SELECT papel FROM convites_privilegiados WHERE email=?", (email,)).fetchone()
            if convite:
                proteger_conta(pessoa, dict(convite))
                conn.execute("DELETE FROM convites_privilegiados WHERE email=?", (email,))
            cadastro = pessoas.por_email(conn, email)
            if cadastro:
                proteger_conta(pessoa, cadastro)
                pid = cadastro["id"]
                if pid == pessoa.get("id"):
                    raise crm_erros.Proibido("Você não pode excluir a própria conta em uso.")
                if cadastro["papel"] == "admin" and cadastro["ativo"] and pessoas.contar_admins(conn) <= 1:
                    raise crm_erros.Conflito("É necessário manter um administrador ativo.")
                conn.execute("DELETE FROM task_events WHERE pessoa_id = ?", (pid,))
                conn.execute("DELETE FROM goal_snapshots WHERE pessoa_id = ?", (pid,))
                conn.execute("UPDATE tasks SET criado_por = NULL WHERE criado_por = ?", (pid,))
                conn.execute("UPDATE profiles SET owner_person_id = NULL WHERE owner_person_id = ?", (pid,))
                conn.execute("DELETE FROM people WHERE id = ?", (pid,))
            conn.execute("DELETE FROM group_contacts WHERE email = ?", (email,))
            conn.commit()
    return {"ok": True}


def _acessos_grupos(conn, pid):
    return [dict(r) for r in conn.execute("""SELECT t.id,t.nome,a.nivel FROM personal_group_access a
        JOIN teams t ON t.id=a.equipe_id WHERE a.profile_id=? ORDER BY t.nome""", (pid,))]


@router.put("/api/profiles/{profile_id}/acesso-grupo")
def definir_acesso_grupo(profile_id: str, dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo(), database.get_db() as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        if pasta_pessoal.dono(conn, profile_id) != pessoa["id"]:
            raise crm_erros.Proibido("Somente o titular pode compartilhar este perfil com grupos.")
        if dados.get("revogar"):
            conn.execute("DELETE FROM personal_group_access WHERE profile_id=? AND equipe_id=?", (profile_id,dados.get("equipe_id")))
        else:
            grupo, nivel = dados.get("grupo"), dados.get("nivel")
            if nivel not in ("ver", "usar"):
                raise crm_erros.Invalido("Escolha uma permissão válida.")
            if not acesso_perfis.e_admin(pessoa) and None not in acesso_perfis.pastas_da_pessoa(conn,pessoa["id"]).get(grupo, ()):
                raise crm_erros.Proibido("Você não tem acesso a este grupo inteiro.")
            equipe = conn.execute("SELECT id FROM teams WHERE nome=?", (grupo,)).fetchone()
            if not equipe:
                raise crm_erros.Invalido("Grupo indisponível.")
            conn.execute("""INSERT INTO personal_group_access VALUES(?,?,?) ON CONFLICT(profile_id,equipe_id)
                DO UPDATE SET nivel=excluded.nivel""", (profile_id,equipe[0],nivel))
        return {"grupos":_acessos_grupos(conn,profile_id)}
