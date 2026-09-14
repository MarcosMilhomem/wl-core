import re

from pydantic import BaseModel, Field, field_validator

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


class MarcaOut(BaseModel):
    """Os quatro — e apenas quatro — valores que mudam por empresa."""

    nome_exibicao: str
    logo_url: str | None
    brand_accent: str
    brand_accent_soft: str
    brand_on_accent: str


class MarcaIn(BaseModel):
    nome_exibicao: str | None = Field(default=None, min_length=1)
    logo_url: str | None = None
    brand_accent: str | None = None
    brand_accent_soft: str | None = None
    brand_on_accent: str | None = None

    @field_validator("brand_accent", "brand_accent_soft", "brand_on_accent")
    @classmethod
    def _hex_valido(cls, v: str | None) -> str | None:
        if v is not None and not HEX.match(v):
            raise ValueError("cor deve ser hex, ex: #0b7077")
        return v


class ModuloOut(BaseModel):
    modulo: str
    ativo: bool


class ModuloIn(BaseModel):
    ativo: bool
