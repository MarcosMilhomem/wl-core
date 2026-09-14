from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator


class TipoDocumento(str, Enum):
    ORCAMENTO = "ORCAMENTO"
    RECIBO = "RECIBO"
    ORDEM_SERVICO = "ORDEM_SERVICO"


class ItemDocumentoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    quantidade: Decimal = Field(default=Decimal("1"), gt=0)
    preco_unitario: Decimal = Field(ge=0)


class DocumentoIn(BaseModel):
    tipo: TipoDocumento
    titulo: str = Field(min_length=1, max_length=160)
    cliente_id: str | None = None
    itens: list[ItemDocumentoIn] = Field(min_length=1)
    desconto: Decimal = Field(default=Decimal("0"), ge=0)
    observacao: str | None = None
    valido_ate: date | None = None

    @model_validator(mode="after")
    def _orcamento_tem_validade(self) -> "DocumentoIn":
        # Orçamento sem prazo é proposta eterna; o cliente volta em seis meses cobrando o preço.
        if self.tipo is TipoDocumento.ORCAMENTO and self.valido_ate is None:
            raise ValueError("orçamento exige valido_ate")
        return self


class DocumentoDePedidoIn(BaseModel):
    """Gera o documento a partir de uma venda já fechada — o caminho de menos toques."""

    tipo: TipoDocumento = TipoDocumento.RECIBO
    titulo: str | None = None
    observacao: str | None = None
    valido_ate: date | None = None


class AssinaturaOut(BaseModel):
    assinado: bool
    assinado_por: str | None = None
    assinado_em: datetime | None = None
    hash: str | None = None
    codigo: str | None = None


class DocumentoOut(BaseModel):
    id: str
    tipo: TipoDocumento
    numero: int
    titulo: str
    cliente_id: str | None
    pedido_id: str | None
    conteudo: dict
    valido_ate: datetime | None
    criado_em: datetime
    criado_por: str
    assinatura: AssinaturaOut


class VerificacaoOut(BaseModel):
    valida: bool
    motivo: str
    assinado_por: str | None = None
    assinado_em: datetime | None = None
    codigo: str | None = None


class CompartilhamentoOut(BaseModel):
    """Tudo que a tela precisa para o botão de enviar, sem enviar nada por conta própria."""

    url_whatsapp: str
    mensagem: str
    telefone: str | None
    url_pdf: str
