from datetime import date

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import TenantDBDep, exige_modulo
from app.modules.financeiro import service
from app.modules.financeiro.schemas import (
    CategoriaIn,
    CategoriaOut,
    DevedorOut,
    LancamentoIn,
    LancamentoOut,
    MaterializacaoOut,
    ResumoOut,
    TipoLancamento,
)

router = APIRouter(
    prefix="/financeiro", tags=["financeiro"], dependencies=[Depends(exige_modulo("financeiro"))]
)


# -------------------------------------------------------------- categorias ----
@router.get("/categorias", response_model=list[CategoriaOut])
async def listar_categorias(db: TenantDBDep, tipo: TipoLancamento | None = Query(default=None)):
    return await service.listar_categorias(db, tipo)


@router.post("/categorias", response_model=CategoriaOut, status_code=status.HTTP_201_CREATED)
async def criar_categoria(dados: CategoriaIn, db: TenantDBDep):
    """Categoria é livre por empresa: quem define o plano de contas é o cliente."""
    return await service.criar_categoria(db, dados)


@router.put("/categorias/{categoria_id}", response_model=CategoriaOut)
async def atualizar_categoria(categoria_id: str, dados: CategoriaIn, db: TenantDBDep):
    return await service.atualizar_categoria(db, categoria_id, dados)


@router.delete("/categorias/{categoria_id}", status_code=status.HTTP_204_NO_CONTENT)
async def excluir_categoria(categoria_id: str, db: TenantDBDep) -> None:
    await service.excluir_categoria(db, categoria_id)


# ------------------------------------------------------------- lançamentos ----
@router.get("/lancamentos", response_model=list[LancamentoOut])
async def listar_lancamentos(
    db: TenantDBDep,
    inicio: date | None = Query(default=None),
    fim: date | None = Query(default=None),
    tipo: TipoLancamento | None = Query(default=None),
    categoria_id: str | None = Query(default=None),
):
    return await service.listar_lancamentos(db, inicio, fim, tipo, categoria_id)


@router.post("/lancamentos", response_model=LancamentoOut, status_code=status.HTTP_201_CREATED)
async def criar_lancamento(dados: LancamentoIn, db: TenantDBDep):
    """Com `frequencia`, este lançamento vira o molde das próximas ocorrências."""
    return await service.criar_lancamento(db, dados)


@router.get("/lancamentos/{lancamento_id}", response_model=LancamentoOut)
async def obter_lancamento(lancamento_id: str, db: TenantDBDep):
    return await service.obter_lancamento(db, lancamento_id)


@router.put("/lancamentos/{lancamento_id}/pago", response_model=LancamentoOut)
async def marcar_pago(lancamento_id: str, pago: bool, db: TenantDBDep):
    return await service.marcar_pago(db, lancamento_id, pago)


@router.put("/lancamentos/{lancamento_id}/encerrar-recorrencia", response_model=LancamentoOut)
async def encerrar_recorrencia(lancamento_id: str, db: TenantDBDep):
    """Para de gerar dali em diante; o que já foi gerado continua de pé."""
    return await service.encerrar_recorrencia(db, lancamento_id)


@router.delete("/lancamentos/{lancamento_id}", status_code=status.HTTP_204_NO_CONTENT)
async def excluir_lancamento(lancamento_id: str, db: TenantDBDep) -> None:
    await service.excluir_lancamento(db, lancamento_id)


# ------------------------------------------------------ recorrência e resumo ----
@router.post("/recorrencias/materializar", response_model=MaterializacaoOut)
async def materializar(db: TenantDBDep, ate: date | None = Query(default=None)):
    """Gera as ocorrências vencidas. O job diário chama isto; a rota existe para
    forçar manualmente e para o teste. Rodar duas vezes no mesmo dia gera zero."""
    return await service.materializar_recorrencias(db, ate)


@router.get("/resumo", response_model=ResumoOut)
async def resumo(db: TenantDBDep, inicio: date, fim: date):
    """Totais do período e quebra por categoria — alimenta os gráficos."""
    return await service.resumo(db, inicio, fim)


@router.get("/devedores", response_model=list[DevedorOut])
async def devedores(db: TenantDBDep):
    """Quem está devendo, agrupado por cliente — o painel de fiado."""
    return await service.devedores(db)
