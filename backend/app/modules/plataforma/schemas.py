import re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


class SituacaoEmpresa(str, Enum):
    TESTE = "TESTE"
    ATIVA = "ATIVA"
    INADIMPLENTE = "INADIMPLENTE"
    SUSPENSA = "SUSPENSA"
    CANCELADA = "CANCELADA"


class StatusCobranca(str, Enum):
    PENDENTE = "PENDENTE"
    PAGA = "PAGA"
    VENCIDA = "VENCIDA"
    CANCELADA = "CANCELADA"


# ------------------------------------------------------------------- planos ----
class PlanoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    mensalidade: Decimal = Field(ge=0)
    setup: Decimal = Field(default=Decimal("0"), ge=0)
    modulos: list[str] = Field(default_factory=list)


class PlanoOut(BaseModel):
    id: str
    nome: str
    mensalidade: Decimal
    setup: Decimal
    modulos: list[str]
    ativo: bool


# ---------------------------------------------------------------- onboarding ----
class NovoClienteIn(BaseModel):
    """Tudo o que um cliente novo precisa, num pedido só.

    O critério de pronto da fase é "do zero ao primeiro uso em menos de 30 minutos, sem
    tocar em código". Empresa, dono, marca, módulos e contrato nascem juntos.
    """

    nome_empresa: str = Field(min_length=2, max_length=160)
    documento: str | None = None

    # dono da empresa
    nome_responsavel: str = Field(min_length=2)
    email_responsavel: EmailStr
    senha_provisoria: str = Field(min_length=8)

    # marca
    brand_accent: str = "#0b7077"
    brand_accent_soft: str = "#e3f0f0"
    brand_on_accent: str = "#ffffff"
    logo_url: str | None = None

    # contrato
    plano_id: str | None = None
    mensalidade: Decimal | None = Field(default=None, ge=0)
    dia_vencimento: int = Field(default=10, ge=1, le=28)
    modulos: list[str] | None = None
    situacao: SituacaoEmpresa = SituacaoEmpresa.TESTE

    @field_validator("brand_accent", "brand_accent_soft", "brand_on_accent")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not HEX.match(v):
            raise ValueError("cor deve ser hex, ex: #0b7077")
        return v


# ------------------------------------------------------------------ empresas ----
class ModuloResumo(BaseModel):
    modulo: str
    ativo: bool


class EmpresaResumoPlataforma(BaseModel):
    """O que o fornecedor vê de uma empresa. Nenhum dado de negócio entra aqui."""

    id: str
    nome: str
    documento: str | None
    situacao: SituacaoEmpresa
    ativa: bool
    criada_em: datetime
    nome_exibicao: str | None
    brand_accent: str | None
    modulos_ativos: list[str]
    usuarios: int
    plano: str | None
    mensalidade: Decimal | None
    cobrancas_abertas: int
    #: Conta do proprietário verificada pelo fornecedor. Sem isto ninguém na
    #: empresa assina documento — ver `VerificacaoIn`.
    proprietario_verificado: bool = False


class VerificacaoIn(BaseModel):
    """Confere (ou retira) a verificação da conta do proprietário da empresa.

    Quem verifica é o fornecedor, nunca o próprio cliente: a assinatura de documento
    só vale porque alguém de fora confirmou a identidade. Conta que se autoverifica
    não confirma nada.
    """

    verificado: bool
    motivo: str | None = Field(default=None, max_length=200)


class SituacaoIn(BaseModel):
    situacao: SituacaoEmpresa
    motivo: str | None = Field(default=None, max_length=200)


class ModuloIn(BaseModel):
    ativo: bool


class ContratoIn(BaseModel):
    plano_id: str
    mensalidade: Decimal | None = Field(default=None, ge=0)
    dia_vencimento: int = Field(default=10, ge=1, le=28)


# ----------------------------------------------------------------- cobranças ----
class CobrancaOut(BaseModel):
    id: str
    tenant_id: str
    competencia: str
    valor: Decimal
    vencimento: datetime
    status: StatusCobranca
    paga_em: datetime | None
    pix_copia_cola: str | None


class GeracaoCobrancaOut(BaseModel):
    competencia: str
    geradas: int
    puladas: int


# --------------------------------------------------------------------- visão ----
class PanoramaOut(BaseModel):
    empresas: int
    ativas: int
    em_teste: int
    inadimplentes: int
    suspensas: int
    receita_mensal_contratada: Decimal
    cobrancas_abertas: int
    valor_em_aberto: Decimal


class LogOut(BaseModel):
    id: str
    acao: str
    tenant_id: str | None
    empresa: str | None
    autor: str | None
    detalhe: dict | None
    criado_em: datetime


class ContaCriadaOut(BaseModel):
    empresa_id: str
    usuario_id: str
    nome_empresa: str
    email_responsavel: str
    modulos_ativos: list[str]
    situacao: SituacaoEmpresa
    primeiro_acesso: str
