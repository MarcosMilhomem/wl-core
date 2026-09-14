from fastapi import APIRouter, Depends

from app.core.deps import TenantDBDep, exige_papel
from app.modules.whitelabel import service
from app.modules.whitelabel.schemas import MarcaIn, MarcaOut, ModuloIn, ModuloOut

router = APIRouter(prefix="/whitelabel", tags=["whitelabel"])


@router.get("/marca", response_model=MarcaOut)
async def ler_marca(db: TenantDBDep) -> MarcaOut:
    """Lido na carga do app e na troca de empresa; vira três custom properties no front."""
    return await service.ler_marca(db)


@router.put(
    "/marca",
    response_model=MarcaOut,
    dependencies=[Depends(exige_papel("PROPRIETARIO", "ADMIN"))],
)
async def salvar_marca(dados: MarcaIn, db: TenantDBDep) -> MarcaOut:
    return await service.salvar_marca(db, dados)


@router.get("/modulos", response_model=list[ModuloOut])
async def listar_modulos(db: TenantDBDep) -> list[ModuloOut]:
    return await service.listar_modulos(db)


@router.put(
    "/modulos/{modulo}",
    response_model=ModuloOut,
    dependencies=[Depends(exige_papel("PROPRIETARIO"))],
)
async def definir_modulo(modulo: str, dados: ModuloIn, db: TenantDBDep) -> ModuloOut:
    return await service.definir_modulo(db, modulo, dados.ativo)
