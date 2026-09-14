from pydantic import BaseModel, EmailStr, Field


class RegistroIn(BaseModel):
    """Cadastro que já nasce com uma empresa — ninguém usa o sistema sem tenant."""

    nome: str = Field(min_length=2)
    email: EmailStr
    senha: str = Field(min_length=8)
    nome_empresa: str = Field(min_length=2)


class LoginIn(BaseModel):
    email: EmailStr
    senha: str


class EmpresaResumo(BaseModel):
    id: str
    nome: str
    papel: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    empresa_ativa: EmpresaResumo | None
    empresas: list[EmpresaResumo]
    #: O painel do fornecedor so aparece para quem administra a plataforma.
    plataforma_admin: bool = False


class TrocaEmpresaIn(BaseModel):
    empresa_id: str


class TrocaSenhaIn(BaseModel):
    senha_atual: str
    senha_nova: str = Field(min_length=8)


class MeOut(BaseModel):
    """O que a interface precisa saber sobre a própria conta, fora do token."""

    id: str
    nome: str
    email: str
    verificado: bool
    senha_provisoria: bool
