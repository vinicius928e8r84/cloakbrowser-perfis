from typing import Literal

from pydantic import BaseModel, Field


class Contato(BaseModel):
    id: str = Field(min_length=1, max_length=270)
    name: str = Field(max_length=120)
    email: str


class Membro(BaseModel):
    email: str


class Tag(BaseModel):
    tag: str = Field(min_length=1, max_length=60)
    color: str | None = Field(default=None, max_length=40)


class Grupos(BaseModel):
    groups: list[str]
    subdivisions: dict[str, list[str]]
    tags: dict[str, list[Tag]]
    tagsPastas: dict[str, dict[str, list[Tag]]] | None = None
    tagsPerfis: list[Tag] | None = None
    users: list[Contato]
    members: dict[str, list[Membro]]
    membership: dict[str, str]
    subdivisionMembership: dict[str, str | None]


class Alteracao(BaseModel):
    versao: str
    dados: Grupos


class DestinoDePessoa(BaseModel):
    pessoa_id: str
    grupo: str
    subgrupo: str | None = None
    gerenciar: bool | None = None
    permissao_perfis: Literal["ver", "usar", "gerenciar"] | None = None
