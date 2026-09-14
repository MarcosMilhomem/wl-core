from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator


class StatusPedido(str, Enum):
    RASCUNHO = "RASCUNHO"
    ABERTO = "ABERTO"
    EM_PREPARO = "EM_PREPARO"
    PRONTO = "PRONTO"
    ENTREGUE = "ENTREGUE"
    CANCELADO = "CANCELADO"


class FormaPagamento(str, Enum):
    PIX = "PIX"
    CARTAO_CREDITO = "CARTAO_CREDITO"
    CARTAO_DEBITO = "CARTAO_DEBITO"
    DINHEIRO = "DINHEIRO"
    FIADO = "FIADO"


class ItemIn(BaseModel):
    produto_id: str | None = None
    servico_id: str | None = None
    quantidade: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def _exatamente_um(self) -> "ItemIn":
        if bool(self.produto_id) == bool(self.servico_id):
            raise ValueError("informe produto_id ou servico_id, exatamente um")
        return self


class PagamentoIn(BaseModel):
    forma: FormaPagamento
    valor: Decimal = Field(gt=0)


class VendaIn(BaseModel):
    """Venda rápida do PDV: itens + pagamentos numa tacada só."""

    cliente_id: str | None = None
    itens: list[ItemIn] = Field(min_length=1)
    pagamentos: list[PagamentoIn] = Field(min_length=1)
    desconto: Decimal = Field(default=Decimal("0"), ge=0)
    observacao: str | None = None

    @model_validator(mode="after")
    def _fiado_exige_cliente(self) -> "VendaIn":
        # Fiado sem cliente é dívida sem devedor.
        if any(p.forma is FormaPagamento.FIADO for p in self.pagamentos) and not self.cliente_id:
            raise ValueError("venda fiado exige cliente_id")
        return self


class ItemOut(BaseModel):
    id: str
    produto_id: str | None
    servico_id: str | None
    nome: str
    preco_unitario: Decimal
    quantidade: Decimal
    subtotal: Decimal


class PagamentoOut(BaseModel):
    id: str
    forma: FormaPagamento
    valor: Decimal
    pago_em: datetime | None


class PedidoOut(BaseModel):
    id: str
    numero: int
    cliente_id: str | None
    status: StatusPedido
    desconto: Decimal
    total: Decimal
    observacao: str | None
    criado_em: datetime
    confirmado_em: datetime | None
    itens: list[ItemOut] = []
    pagamentos: list[PagamentoOut] = []


class MudancaStatusIn(BaseModel):
    status: StatusPedido
