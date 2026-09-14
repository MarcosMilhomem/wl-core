from fastapi import APIRouter, Depends, Query, status

from app.core.deps import TenantDBDep, exige_modulo
from app.modules.catalogo import service
from app.modules.catalogo.schemas import (
    AjusteEstoqueIn,
    ClienteIn,
    ClienteOut,
    ProdutoIn,
    ProdutoOut,
    ServicoIn,
    ServicoOut,
)

# Módulo desligado em EmpresaModulo responde 403 em todas as rotas abaixo.
router = APIRouter(
    prefix="/catalogo", tags=["catalogo"], dependencies=[Depends(exige_modulo("catalogo"))]
)


# ---------------------------------------------------------------- clientes ----
@router.get("/clientes", response_model=list[ClienteOut])
async def listar_clientes(db: TenantDBDep, busca: str | None = Query(default=None)):
    return await service.listar_clientes(db, busca)


@router.post("/clientes", response_model=ClienteOut, status_code=status.HTTP_201_CREATED)
async def criar_cliente(dados: ClienteIn, db: TenantDBDep):
    return await service.criar_cliente(db, dados)


@router.get("/clientes/{cliente_id}", response_model=ClienteOut)
async def obter_cliente(cliente_id: str, db: TenantDBDep):
    return await service.obter_cliente(db, cliente_id)


@router.put("/clientes/{cliente_id}", response_model=ClienteOut)
async def atualizar_cliente(cliente_id: str, dados: ClienteIn, db: TenantDBDep):
    return await service.atualizar_cliente(db, cliente_id, dados)


@router.delete("/clientes/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
async def arquivar_cliente(cliente_id: str, db: TenantDBDep) -> None:
    await service.arquivar_cliente(db, cliente_id)


# ---------------------------------------------------------------- produtos ----
@router.get("/produtos", response_model=list[ProdutoOut])
async def listar_produtos(
    db: TenantDBDep,
    busca: str | None = Query(default=None),
    codigo_barras: str | None = Query(default=None, description="leitura do scanner do PDV"),
):
    return await service.listar_produtos(db, busca, codigo_barras)


@router.get("/produtos/abaixo-do-minimo", response_model=list[ProdutoOut])
async def abaixo_do_minimo(db: TenantDBDep):
    return await service.produtos_abaixo_do_minimo(db)


@router.post("/produtos", response_model=ProdutoOut, status_code=status.HTTP_201_CREATED)
async def criar_produto(dados: ProdutoIn, db: TenantDBDep):
    return await service.criar_produto(db, dados)


@router.get("/produtos/{produto_id}", response_model=ProdutoOut)
async def obter_produto(produto_id: str, db: TenantDBDep):
    return await service.obter_produto_out(db, produto_id)


@router.put("/produtos/{produto_id}", response_model=ProdutoOut)
async def atualizar_produto(produto_id: str, dados: ProdutoIn, db: TenantDBDep):
    return await service.atualizar_produto(db, produto_id, dados)


@router.post("/produtos/{produto_id}/estoque", response_model=ProdutoOut)
async def ajustar_estoque(produto_id: str, dados: AjusteEstoqueIn, db: TenantDBDep):
    """Entrada de compra, perda ou correção de inventário. A baixa de venda não passa
    por aqui — ela acontece dentro da transação da venda."""
    return await service.ajustar_estoque(db, produto_id, dados.quantidade, dados.motivo)


@router.delete("/produtos/{produto_id}", status_code=status.HTTP_204_NO_CONTENT)
async def arquivar_produto(produto_id: str, db: TenantDBDep) -> None:
    await service.arquivar_produto(db, produto_id)


# ---------------------------------------------------------------- serviços ----
@router.get("/servicos", response_model=list[ServicoOut])
async def listar_servicos(db: TenantDBDep, busca: str | None = Query(default=None)):
    return await service.listar_servicos(db, busca)


@router.post("/servicos", response_model=ServicoOut, status_code=status.HTTP_201_CREATED)
async def criar_servico(dados: ServicoIn, db: TenantDBDep):
    return await service.criar_servico(db, dados)


@router.get("/servicos/{servico_id}", response_model=ServicoOut)
async def obter_servico(servico_id: str, db: TenantDBDep):
    return await service.obter_servico_out(db, servico_id)


@router.put("/servicos/{servico_id}", response_model=ServicoOut)
async def atualizar_servico(servico_id: str, dados: ServicoIn, db: TenantDBDep):
    return await service.atualizar_servico(db, servico_id, dados)


@router.delete("/servicos/{servico_id}", status_code=status.HTTP_204_NO_CONTENT)
async def arquivar_servico(servico_id: str, db: TenantDBDep) -> None:
    await service.arquivar_servico(db, servico_id)
