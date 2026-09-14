from fastapi import APIRouter, Depends, Query, status

from app.core.deps import TenantDBDep, exige_modulo
from app.modules.vendas import service
from app.modules.vendas.schemas import MudancaStatusIn, PedidoOut, StatusPedido, VendaIn

router = APIRouter(
    prefix="/vendas", tags=["vendas"], dependencies=[Depends(exige_modulo("vendas"))]
)


@router.post("/", response_model=PedidoOut, status_code=status.HTTP_201_CREATED)
async def confirmar_venda(dados: VendaIn, db: TenantDBDep):
    """Fecha a venda: pedido, baixa de estoque, pagamentos e lançamento financeiro,
    tudo numa transação. Não sobra passo manual depois."""
    return await service.confirmar_venda(db, dados)


@router.get("/", response_model=list[PedidoOut])
async def listar_pedidos(db: TenantDBDep, status_filtro: StatusPedido | None = Query(default=None)):
    return await service.listar_pedidos(db, status_filtro)


@router.get("/kanban", response_model=dict[str, list[PedidoOut]])
async def kanban(db: TenantDBDep):
    """Fila de pedidos por coluna."""
    return await service.quadro_kanban(db)


@router.get("/{pedido_id}", response_model=PedidoOut)
async def obter_pedido(pedido_id: str, db: TenantDBDep):
    return await service.obter_pedido(db, pedido_id)


@router.put("/{pedido_id}/status", response_model=PedidoOut)
async def mudar_status(pedido_id: str, dados: MudancaStatusIn, db: TenantDBDep):
    """Movimento no Kanban. Cancelar devolve o estoque e desfaz o lançamento."""
    return await service.mudar_status(db, pedido_id, dados.status)
