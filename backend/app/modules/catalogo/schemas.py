from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ClienteIn(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    telefone: str | None = None
    documento: str | None = None
    email: str | None = None
    observacao: str | None = None


class ClienteOut(ClienteIn):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ativo: bool


class ProdutoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    descricao: str | None = None
    preco: Decimal = Field(ge=0, decimal_places=2)
    codigo_barras: str | None = Field(default=None, max_length=64)
    controla_estoque: bool = True
    estoque_atual: Decimal = Field(default=Decimal("0"), ge=0)
    estoque_minimo: Decimal = Field(default=Decimal("0"), ge=0)


class ProdutoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nome: str
    descricao: str | None
    preco: Decimal
    codigo_barras: str | None = None
    controla_estoque: bool
    estoque_atual: Decimal
    estoque_minimo: Decimal
    ativo: bool


class ServicoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    descricao: str | None = None
    preco: Decimal = Field(ge=0, decimal_places=2)
    duracao_minutos: int | None = Field(default=None, gt=0)


class ServicoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nome: str
    descricao: str | None
    preco: Decimal
    duracao_minutos: int | None = None
    ativo: bool


class AjusteEstoqueIn(BaseModel):
    """Ajuste manual — entrada de compra, perda, correção de inventário."""

    quantidade: Decimal = Field(description="positiva para entrada, negativa para saída")
    motivo: str = Field(min_length=1, max_length=200)
