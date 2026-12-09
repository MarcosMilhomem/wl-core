from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TipoLocal(str, Enum):
    DEPOSITO = "DEPOSITO"
    LOJA = "LOJA"


class LocalIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    tipo: TipoLocal = TipoLocal.LOJA
    unidade: str = Field(default="peça", min_length=1, max_length=20)


class LocalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nome: str
    tipo: TipoLocal
    unidade: str
    ativo: bool


class MotivoEntrada(str, Enum):
    """Lista fechada: relatório por motivo só funciona se o motivo não for texto livre."""

    SEM_NOTA = "SEM_NOTA"
    DEVOLUCAO = "DEVOLUCAO"
    CORRECAO = "CORRECAO"
    OUTRO = "OUTRO"


ROTULO_MOTIVO = {
    MotivoEntrada.SEM_NOTA: "Mercadoria sem nota",
    MotivoEntrada.DEVOLUCAO: "Devolução de cliente",
    MotivoEntrada.CORRECAO: "Correção de contagem",
    MotivoEntrada.OUTRO: "Outro",
}


class _ComMotivo(BaseModel):
    motivo: MotivoEntrada
    detalhe: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def _outro_exige_detalhe(self):
        if self.motivo is MotivoEntrada.OUTRO and not (self.detalhe or "").strip():
            raise ValueError("motivo OUTRO exige detalhe")
        return self


class EntradaIn(_ComMotivo):
    produto_id: str
    local_id: str
    quantidade: Decimal = Field(gt=0)
    onde_fica: str | None = Field(default=None, max_length=80)


class AjusteLocalIn(_ComMotivo):
    produto_id: str
    local_id: str
    quantidade: Decimal = Field(description="positiva soma, negativa tira")

    @model_validator(mode="after")
    def _nao_zero(self):
        if self.quantidade == 0:
            raise ValueError("ajuste de quantidade zero não muda nada")
        return self


class TransferenciaIn(BaseModel):
    """Descida do depósito para a loja, ou envio para uma filial."""

    produto_id: str
    origem_id: str
    destino_id: str
    quantidade: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def _locais_diferentes(self):
        if self.origem_id == self.destino_id:
            raise ValueError("origem e destino são o mesmo local")
        return self


class OndeFicaIn(BaseModel):
    onde_fica: str | None = Field(default=None, max_length=80)


class SaldoOut(BaseModel):
    produto_id: str
    produto_nome: str
    local_id: str
    local_nome: str
    unidade: str
    quantidade: Decimal
    onde_fica: str | None = None
