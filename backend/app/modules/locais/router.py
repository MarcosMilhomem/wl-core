from fastapi import APIRouter, Depends, Query, status

from app.core.deps import TenantDBDep, exige_modulo
from app.modules.locais import service
from app.modules.locais.schemas import (
    AjusteLocalIn,
    EntradaIn,
    LocalIn,
    LocalOut,
    OndeFicaIn,
    SaldoOut,
    TransferenciaIn,
)

router = APIRouter(
    prefix="/locais", tags=["locais"], dependencies=[Depends(exige_modulo("locais"))]
)


@router.get("", response_model=list[LocalOut])
async def listar_locais(db: TenantDBDep):
    return await service.listar_locais(db)


@router.post("", response_model=LocalOut, status_code=status.HTTP_201_CREATED)
async def criar_local(dados: LocalIn, db: TenantDBDep):
    return await service.criar_local(db, dados)


@router.get("/saldos", response_model=list[SaldoOut])
async def listar_saldos(db: TenantDBDep, local_id: str | None = Query(default=None)):
    return await service.listar_saldos(db, local_id)


@router.post("/entradas", response_model=SaldoOut, status_code=status.HTTP_201_CREATED)
async def entrada(dados: EntradaIn, db: TenantDBDep):
    return await service.entrada(db, dados)


@router.post("/ajustes", response_model=SaldoOut, status_code=status.HTTP_201_CREATED)
async def ajustar(dados: AjusteLocalIn, db: TenantDBDep):
    return await service.ajustar(db, dados)


@router.post("/transferencias", response_model=list[SaldoOut], status_code=status.HTTP_201_CREATED)
async def transferir(dados: TransferenciaIn, db: TenantDBDep):
    return await service.transferir(db, dados)


@router.put("/{local_id}/produtos/{produto_id}/onde-fica", response_model=SaldoOut)
async def definir_onde_fica(local_id: str, produto_id: str, dados: OndeFicaIn, db: TenantDBDep):
    return await service.definir_onde_fica(db, produto_id, local_id, dados.onde_fica)
