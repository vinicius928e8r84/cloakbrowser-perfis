from pydantic import BaseModel, ConfigDict, Field


class OpcoesLote(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    total_urls: int = Field(ge=1, le=999)
    profundidade: int = Field(ge=1, le=3)
    segundos_por_url: int = Field(ge=1, le=999)
    urls_padrao: bool
    usar_email: bool = False
    conferir_email: bool = False
