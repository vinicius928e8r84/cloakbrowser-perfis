from __future__ import annotations

from fastapi import APIRouter, Body, Depends

from . import acesso_perfis, crm_erros, crm_identidade, database, equipes, pessoas

router = APIRouter()


@router.get("/api/pessoas")
def listar_pessoas(
    equipe_id: str | None = None,
    papel: str | None = None,
    ativo: bool | None = None,
    busca: str | None = None,
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with database.get_db() as conn:
        itens = pessoas.listar(conn, equipe_id, papel, ativo, busca)
        for item in itens:
            item["equipes"] = equipes.equipes_da_pessoa(conn, item["id"])
    return {"itens": itens, "proximo": None}


@router.post("/api/pessoas", status_code=201)
def criar_pessoa(
    dados: dict = Body(...), pessoa: dict = Depends(crm_identidade.pessoa_atual)
):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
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
        acesso_perfis.exigir_admin(pessoa)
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
            return pessoas.atualizar(
                conn, pessoa_id, dados.get("nome"), dados.get("papel"), dados.get("ativo")
            )


@router.delete("/api/pessoas/{pessoa_id}")
def desativar_pessoa(pessoa_id: str, pessoa: dict = Depends(crm_identidade.pessoa_atual)):
    with crm_erros.traduzindo():
        acesso_perfis.exigir_admin(pessoa)
        with database.get_db() as conn:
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
            return equipes.criar(conn, dados.get("nome"), dados.get("descricao"))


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
            return {"itens": acesso_perfis.listar_acesso(conn, profile_id)}


@router.post("/api/profiles/{profile_id}/acesso", status_code=201)
def liberar_perfil(
    profile_id: str,
    dados: dict = Body(...),
    pessoa: dict = Depends(crm_identidade.pessoa_atual),
):
    with crm_erros.traduzindo():
        with database.get_db() as conn:
            nivel = acesso_perfis.nivel_no_perfil(conn, pessoa, profile_id)
            if nivel is None or nivel < acesso_perfis.NIVEIS["administrar"]:
                raise crm_erros.Proibido("Só quem administra o perfil pode liberar acesso.")
            acesso_perfis.liberar(
                conn, profile_id, dados.get("pessoa_id") or "", dados.get("nivel") or "ver"
            )
            return {"itens": acesso_perfis.listar_acesso(conn, profile_id)}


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
