import re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.modules.financeiro.recorrencia import Frequencia

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


class TipoLancamento(str, Enum):
    RECEITA = "RECEITA"
    DESPESA = "DESPESA"


class CategoriaIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    tipo: TipoLancamento
    cor: str = "#767d8c"

    @model_validator(mode="after")
    def _cor_hex(self) -> "CategoriaIn":
        if not HEX.match(self.cor):
            raise ValueError("cor deve ser hex, ex: #767d8c")
        return self


class CategoriaOut(BaseModel):
    id: str
    nome: str
    tipo: TipoLancamento
    cor: str


class LancamentoIn(BaseModel):
    descricao: str = Field(min_length=1, max_length=200)
    valor: Decimal = Field(gt=0)
    tipo: TipoLancamento
    data: date
    categoria_id: str | None = None
    pago: bool = True

    # -- recorrência (opcional) -------------------------------------------------
    frequencia: Frequencia | None = None
    recorrencia_ate: date | None = None

    @model_validator(mode="after")
    def _fim_exige_recorrencia(self) -> "LancamentoIn":
        if self.recorrencia_ate and not self.frequencia:
            raise ValueError("recorrencia_ate exige frequencia")
        if self.recorrencia_ate and self.recorrencia_ate < self.data:
            raise ValueError("recorrencia_ate não pode ser antes da data inicial")
        return self


class LancamentoOut(BaseModel):
    id: str
    descricao: str
    valor: Decimal
    tipo: TipoLancamento
    data: datetime
    pago: bool
    categoria_id: str | None
    pedido_id: str | None
    frequencia: Frequencia | None
    proxima_ocorrencia: datetime | None
    recorrencia_ate: datetime | None
    recorrencia_origem_id: str | None

    @property
    def e_recorrente(self) -> bool:
        return self.frequencia is not None


class LinhaResumo(BaseModel):
    categoria_id: str | None
    categoria_nome: str
    cor: str
    tipo: TipoLancamento
    total: Decimal
    quantidade: int


class ResumoOut(BaseModel):
    """Alimenta os gráficos por categoria."""

    inicio: date
    fim: date
    receitas: Decimal
    despesas: Decimal
    saldo: Decimal
    a_receber: Decimal
    a_pagar: Decimal
    por_categoria: list[LinhaResumo]


class MaterializacaoOut(BaseModel):
    geradas: int
    ate: date

class LancamentoDevedorOut(BaseModel):
    """A parcela: um lancamento em aberto, com o pedido de origem para dar contexto."""

    id: str
    descricao: str
    valor: Decimal
    data: datetime
    pedido_id: str | None
    pedido_numero: int | None


class DevedorOut(BaseModel):
    """Um cliente e o que ele deve - o que a lista de lancamentos, isolada, nao mostra:
    quem, no total, esta devendo, e nao so quanto entrou fiado em uma data qualquer."""

    cliente_id: str
    cliente_nome: str
    cliente_telefone: str | None
    total: Decimal
    lancamentos: list[LancamentoDevedorOut]

