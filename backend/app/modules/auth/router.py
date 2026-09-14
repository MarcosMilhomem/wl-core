from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.deps import IdentidadeDep, PrismaDep
from app.modules.auth import service
from app.modules.auth.schemas import LoginIn, MeOut, RegistroIn, TokenOut, TrocaEmpresaIn, TrocaSenhaIn

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/registro", response_model=TokenOut, status_code=201)
async def registro(dados: RegistroIn, prisma: PrismaDep) -> TokenOut:
    return await service.registrar(prisma, dados)


@router.post("/login", response_model=TokenOut)
async def login(dados: LoginIn, prisma: PrismaDep) -> TokenOut:
    return await service.login(prisma, dados)


@router.post("/empresa-ativa", response_model=TokenOut)
async def empresa_ativa(
    dados: TrocaEmpresaIn, ident: IdentidadeDep, prisma: PrismaDep
) -> TokenOut:
    """Trocar de empresa emite um token novo. O anterior continua válido até expirar,
    preso à empresa antiga — nenhum token carrega duas empresas."""
    return await service.trocar_empresa(prisma, ident.usuario_id, dados.empresa_id)


@router.get("/me", response_model=MeOut)
async def me(ident: IdentidadeDep, prisma: PrismaDep) -> MeOut:
    """A interface consulta aqui se a senha ainda é a provisória do onboarding."""
    return await service.obter_me(prisma, ident.usuario_id)


@router.put("/senha", status_code=204)
async def trocar_senha(dados: TrocaSenhaIn, ident: IdentidadeDep, prisma: PrismaDep) -> None:
    await service.trocar_senha(prisma, ident.usuario_id, dados)
