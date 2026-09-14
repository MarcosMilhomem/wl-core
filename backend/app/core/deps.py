"""Dependências de request: quem é o usuário, qual a empresa ativa, o que está ligado.

O tenant nunca vem de header nem de body — sai do token, que só é emitido depois de
conferir o vínculo em UsuarioEmpresa. Essa é a única porta.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prisma import Prisma

from app.core.db import get_prisma
from app.core.plataforma import PlataformaDB
from app.core.security import ler_access_token
from app.core.tenancy import TenantDB

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Identidade:
    usuario_id: str
    tenant_id: str | None
    papel: str | None
    plataforma_admin: bool = False


async def identidade_atual(
    cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Identidade:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Autenticação necessária")
    try:
        payload = ler_access_token(cred.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido ou expirado")
    return Identidade(
        usuario_id=payload["sub"],
        tenant_id=payload.get("tid"),
        papel=payload.get("papel"),
        plataforma_admin=bool(payload.get("plat", False)),
    )


async def empresa_ativa(
    ident: Annotated[Identidade, Depends(identidade_atual)],
) -> Identidade:
    if not ident.tenant_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nenhuma empresa ativa; escolha uma em POST /auth/empresa-ativa",
        )
    return ident


def prisma_cliente() -> Prisma:
    return get_prisma()


async def db_tenant(
    ident: Annotated[Identidade, Depends(empresa_ativa)],
    prisma: Annotated[Prisma, Depends(prisma_cliente)],
) -> TenantDB:
    """O único acesso a dados que os módulos de negócio recebem."""
    return TenantDB(prisma, ident.tenant_id)  # type: ignore[arg-type]


def exige_papel(*papeis: str):
    async def _checar(ident: Annotated[Identidade, Depends(empresa_ativa)]) -> Identidade:
        if ident.papel not in papeis:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Papel insuficiente")
        return ident

    return _checar


def exige_modulo(nome: str):
    """Módulo desligado responde 403 — a navegação esconde, a API recusa."""

    async def _checar(
        ident: Annotated[Identidade, Depends(empresa_ativa)],
        prisma: Annotated[Prisma, Depends(prisma_cliente)],
    ) -> Identidade:
        flag = await prisma.empresamodulo.find_first(
            where={"tenantId": ident.tenant_id, "modulo": nome}
        )
        if flag is None or not flag.ativo:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"Módulo '{nome}' não contratado para esta empresa"
            )
        return ident

    return _checar


async def admin_de_plataforma(
    ident: Annotated[Identidade, Depends(identidade_atual)],
    prisma: Annotated[Prisma, Depends(prisma_cliente)],
) -> Identidade:
    """Porta das rotas /plataforma/*.

    Confere o claim e reconfere a flag no banco: revogar o acesso de alguem nao pode
    depender de esperar o token dele expirar.
    """
    if not ident.plataforma_admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nao encontrado")

    usuario = await prisma.usuario.find_unique(where={"id": ident.usuario_id})
    if usuario is None or not usuario.ativo or not usuario.plataformaAdmin:
        # 404 e nao 403: a existencia do painel de plataforma nao se confirma para
        # quem nao e administrador dele.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nao encontrado")
    return ident


async def db_plataforma(
    _: Annotated[Identidade, Depends(admin_de_plataforma)],
    prisma: Annotated[Prisma, Depends(prisma_cliente)],
) -> PlataformaDB:
    return PlataformaDB(prisma)


IdentidadeDep = Annotated[Identidade, Depends(identidade_atual)]
AdminPlataformaDep = Annotated[Identidade, Depends(admin_de_plataforma)]
PlataformaDBDep = Annotated[PlataformaDB, Depends(db_plataforma)]
EmpresaAtivaDep = Annotated[Identidade, Depends(empresa_ativa)]
TenantDBDep = Annotated[TenantDB, Depends(db_tenant)]
PrismaDep = Annotated[Prisma, Depends(prisma_cliente)]
