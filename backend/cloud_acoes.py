from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from . import acesso_perfis, crm_tarefas_routes, database, ip_de_origem, lixeira, pastas_acesso
from .browser_manager import test_proxy
from .cloud_api import conta_de_acoes
from .cloud_grupos import Destino, mover_perfil
from .cloud_perfis import Editavel, Perfil, perfil_editavel, perfil_visivel, resumo
from .models import ProfileCreate, ProfileUpdate, TagCreate

router = APIRouter(prefix="/cloud-api/v1/perfis", dependencies=[Depends(conta_de_acoes)])
Conta = Annotated[dict, Depends(conta_de_acoes)]
Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Pedido(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Tag(Pedido):
    tag: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    color: str | None = Field(None, pattern="^#[a-fA-F0-9]{6}$")


class Edicao(Pedido):
    name: Nome | None = None
    tags: list[Tag] | None = Field(None, max_length=100)
    color_scheme: Literal["light", "dark", "no-preference"] | None = None
    search_engine: Literal["google", "bing", "duckduckgo", "none"] | None = None

    @model_validator(mode="after")
    def conferir(self):
        if not self.model_fields_set or any(getattr(self, k) is None for k in self.model_fields_set):
            raise ValueError("Informe os valores a alterar.")
        tags = [t.tag for t in self.tags or []]
        if len(tags) != len(set(tags)):
            raise ValueError("Há tags repetidas.")
        return self


class Copia(Pedido):
    name: Nome


class Tarefa(Pedido):
    titulo: Nome
    descricao: str = ""
    prazo: str | None = None
    responsavel_id: str | None = None


@router.get("/{id}/preferencias")
def preferencias(perfil: Perfil):
    return {"color_scheme": perfil["color_scheme"], "search_engine": perfil["search_engine"],
            "tags": [{"tag": tag["tag"], "color": tag.get("color")} for tag in perfil["tags"]]}


@router.patch("/{id}")
async def editar(perfil: Editavel, pedido: Edicao, pessoa: Conta):
    from .profile_routes import atualizar_para_pessoa

    atualizado = await atualizar_para_pessoa(perfil["id"], ProfileUpdate(**pedido.model_dump(exclude_unset=True)), pessoa)
    return {**resumo(atualizado.model_dump()), "color_scheme": atualizado.color_scheme, "search_engine": atualizado.search_engine}


@router.post("/{id}/duplicar", status_code=201)
async def duplicar(perfil: Editavel, pedido: Copia, pessoa: Conta, request: Request):
    from .profile_routes import criar_para_pessoa

    dados = ProfileCreate(name=pedido.name, notes=perfil["notes"], tags=[TagCreate(**t) for t in perfil["tags"]],
                          color_scheme=perfil["color_scheme"], search_engine=perfil["search_engine"])
    return resumo((await criar_para_pessoa(dados, request, pessoa)).model_dump())


@router.post("/{id}/tarefas", status_code=201)
def criar_tarefa(perfil: Editavel, pessoa: Conta, pedido: Tarefa):
    return crm_tarefas_routes.criar_tarefa({**pedido.model_dump(), "links": [{"kind": "perfil", "ref_id": perfil["id"]}]}, pessoa)


@router.post("/{id}/fechar")
async def fechar(perfil: Editavel):
    from .profile_routes import stop_profile

    return await stop_profile(perfil["id"])


@router.post("/{id}/testar-conexao")
async def testar_conexao(perfil: Editavel):
    if not perfil["proxy"]:
        return {"ok": bool(await ip_de_origem.ip_publico())}
    try:
        resultado = await test_proxy(perfil["proxy"])
    except ValueError:
        raise HTTPException(422, "Confira a configuração de rede do perfil.") from None
    return {"ok": bool(resultado.get("ok")), "latency_ms": resultado.get("latency_ms")}


@router.get("/lixeira")
def arquivados(pessoa: Conta):
    with database.get_db() as conn:
        itens = conn.execute("SELECT id,name,archived_at FROM profiles WHERE archived_at IS NOT NULL ORDER BY archived_at DESC")
        return [dict(p) for p in pastas_acesso.visiveis_da_pessoa(conn, pessoa, itens)]


def arquivado(id: str, pessoa: Conta):
    with database.get_db() as conn:
        linha = conn.execute("SELECT archived_at FROM profiles WHERE id=?", (id,)).fetchone()
        if not linha or not linha[0] or not acesso_perfis.pode_ver_perfil(conn, pessoa, id):
            raise HTTPException(404, "Perfil arquivado não encontrado.")
        if not acesso_perfis.pode_editar_perfil(conn, pessoa, id):
            raise HTTPException(403, "Sem permissão para editar este perfil.")
    return id


@router.post("/lixeira/{id}/restaurar")
async def restaurar(pid: Annotated[str, Depends(arquivado)]):
    from .profile_routes import unarchive_profile

    return resumo((await unarchive_profile(pid)).model_dump())


@router.delete("/lixeira/{id}", status_code=204)
async def apagar(pid: Annotated[str, Depends(arquivado)]):
    await lixeira.apagar(pid)


class Lote(Pedido):
    ids: list[str] = Field(min_length=1, max_length=100)
    destino: Destino | None = None


@router.post("/lote/{acao}")
async def em_lote(acao: Literal["mover", "arquivar"], pedido: Lote, pessoa: Conta):
    from .profile_routes import archive_profile

    if (acao == "mover") != (pedido.destino is not None):
        raise HTTPException(422, "Informe destino somente para mover.")
    itens = []
    for pid in dict.fromkeys(pedido.ids):
        try:
            if pedido.destino:
                mover_perfil(pid, pedido.destino, pessoa)
            else:
                perfil_editavel(perfil_visivel(pid, pessoa), pessoa)
                await archive_profile(pid)
            itens.append({"id": pid, "status": 200})
        except HTTPException as erro:
            itens.append({"id": pid, "status": erro.status_code, "detail": erro.detail})
    return {"itens": itens}
