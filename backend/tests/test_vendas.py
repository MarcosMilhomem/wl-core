"""Regras da venda: baixa de estoque, lançamento financeiro e atomicidade.

Critério de pronto da Fase 1: fechar uma venda baixa o estoque e cria o lançamento
sem nenhum passo manual. Aqui isso é exercitado contra o fake em memória; o mesmo
percurso pela API está em test_isolamento_api.py, marcado `integracao`.
"""
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.core.tenancy import TenantDB
from app.modules.catalogo import service as catalogo
from app.modules.catalogo.schemas import ClienteIn, ProdutoIn, ServicoIn
from app.modules.vendas import service as vendas
from app.modules.vendas.schemas import (
    FormaPagamento,
    ItemIn,
    PagamentoIn,
    StatusPedido,
    VendaIn,
)
from tests.fake_prisma import FakePrisma

EMPRESA = "tenant-a"


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
def db(prisma: FakePrisma) -> TenantDB:
    return TenantDB(prisma, EMPRESA)


@pytest.fixture
async def produto(db: TenantDB):
    return await catalogo.criar_produto(
        db,
        ProdutoIn(
            nome="Espetinho de carne",
            preco=Decimal("12.00"),
            codigo_barras="7891000100103",
            estoque_atual=Decimal("10"),
        ),
    )


@pytest.fixture
async def cliente(db: TenantDB):
    return await catalogo.criar_cliente(db, ClienteIn(nome="Maria"))


def _venda(produto_id: str, qtd: str, forma: FormaPagamento, valor: str, cliente_id=None):
    return VendaIn(
        cliente_id=cliente_id,
        itens=[ItemIn(produto_id=produto_id, quantidade=Decimal(qtd))],
        pagamentos=[PagamentoIn(forma=forma, valor=Decimal(valor))],
    )


# ------------------------------------------------- o caminho feliz, completo --
async def test_venda_baixa_estoque_e_cria_lancamento_sem_passo_manual(db, prisma, produto):
    pedido = await vendas.confirmar_venda(
        db, _venda(produto.id, "3", FormaPagamento.PIX, "36.00")
    )

    assert pedido.status is StatusPedido.ABERTO
    assert pedido.total == Decimal("36.00")
    assert pedido.numero == 1

    # estoque baixou
    atual = await catalogo.obter_produto_out(db, produto.id)
    assert Decimal(atual.estoque_atual) == Decimal("7")

    # o movimento ficou registrado, com o motivo e o saldo resultante
    movimentos = await db.movimentoestoque.find_many(where={"produtoId": produto.id})
    saida = [m for m in movimentos if m["tipo"] == "SAIDA"]
    assert len(saida) == 1
    assert Decimal(saida[0]["saldoApos"]) == Decimal("7")
    assert saida[0]["pedidoId"] == pedido.id

    # o lançamento financeiro apareceu sozinho, já pago
    lancamentos = await db.lancamentofinanceiro.find_many()
    assert len(lancamentos) == 1
    assert Decimal(lancamentos[0]["valor"]) == Decimal("36.00")
    assert lancamentos[0]["tipo"] == "RECEITA"
    assert lancamentos[0]["pago"] is True
    assert lancamentos[0]["pedidoId"] == pedido.id


async def test_servico_nao_mexe_em_estoque(db):
    servico = await catalogo.criar_servico(
        db, ServicoIn(nome="Troca de óleo", preco=Decimal("80.00"))
    )
    venda = VendaIn(
        itens=[ItemIn(servico_id=servico.id, quantidade=Decimal("1"))],
        pagamentos=[PagamentoIn(forma=FormaPagamento.DINHEIRO, valor=Decimal("80.00"))],
    )
    pedido = await vendas.confirmar_venda(db, venda)

    assert pedido.total == Decimal("80.00")
    assert await db.movimentoestoque.find_many() == []


# ----------------------------------------------------- os casos que o plano pede --
async def test_venda_com_estoque_insuficiente_e_recusada(db, prisma, produto):
    with pytest.raises(HTTPException) as erro:
        await vendas.confirmar_venda(db, _venda(produto.id, "99", FormaPagamento.PIX, "1188.00"))

    assert erro.value.status_code == 409
    assert "Estoque insuficiente" in erro.value.detail

    # e nada sobrou pelo caminho: nem pedido, nem item, nem lançamento
    assert prisma.pedido.linhas == []
    assert prisma.itempedido.linhas == []
    assert prisma.lancamentofinanceiro.linhas == []
    atual = await catalogo.obter_produto_out(db, produto.id)
    assert Decimal(atual.estoque_atual) == Decimal("10")


async def test_venda_fiado_gera_receita_a_receber(db, produto, cliente):
    pedido = await vendas.confirmar_venda(
        db, _venda(produto.id, "2", FormaPagamento.FIADO, "24.00", cliente_id=cliente.id)
    )

    # O estoque baixa igual — o produto saiu da prateleira.
    atual = await catalogo.obter_produto_out(db, produto.id)
    assert Decimal(atual.estoque_atual) == Decimal("8")

    # Mas o dinheiro não entrou: lançamento existe e está pendente.
    lancamento = (await db.lancamentofinanceiro.find_many())[0]
    assert lancamento["pago"] is False
    pagamento = (await db.pagamento.find_many())[0]
    assert pagamento["pagoEm"] is None
    assert pedido.pagamentos[0].forma is FormaPagamento.FIADO


async def test_fiado_sem_cliente_nao_passa_da_validacao(produto):
    # Dívida sem devedor não é fiado, é prejuízo.
    with pytest.raises(ValueError, match="cliente_id"):
        VendaIn(
            itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("1"))],
            pagamentos=[PagamentoIn(forma=FormaPagamento.FIADO, valor=Decimal("12.00"))],
        )


async def test_rollback_desfaz_a_venda_inteira_quando_o_segundo_item_falha(db, prisma):
    """O caso perigoso: o primeiro item baixa, o segundo não tem estoque.

    Sem transação, sobraria uma venda pela metade — estoque baixado de um produto,
    pedido inexistente ou pedido sem lançamento. O teste prova que não sobra nada.
    """
    ok = await catalogo.criar_produto(
        db, ProdutoIn(nome="Refrigerante", preco=Decimal("6.00"), estoque_atual=Decimal("50"))
    )
    faltando = await catalogo.criar_produto(
        db, ProdutoIn(nome="Cerveja", preco=Decimal("9.00"), estoque_atual=Decimal("1"))
    )

    venda = VendaIn(
        itens=[
            ItemIn(produto_id=ok.id, quantidade=Decimal("2")),
            ItemIn(produto_id=faltando.id, quantidade=Decimal("5")),
        ],
        pagamentos=[PagamentoIn(forma=FormaPagamento.DINHEIRO, valor=Decimal("57.00"))],
    )

    with pytest.raises(HTTPException) as erro:
        await vendas.confirmar_venda(db, venda)
    assert erro.value.status_code == 409

    # O estoque do primeiro produto voltou ao que era.
    assert Decimal((await catalogo.obter_produto_out(db, ok.id)).estoque_atual) == Decimal("50")
    assert Decimal(
        (await catalogo.obter_produto_out(db, faltando.id)).estoque_atual
    ) == Decimal("1")

    # E nenhum resíduo: sem pedido, sem item, sem movimento de saída, sem lançamento.
    assert prisma.pedido.linhas == []
    assert prisma.itempedido.linhas == []
    assert prisma.pagamento.linhas == []
    assert prisma.lancamentofinanceiro.linhas == []
    assert [m for m in prisma.movimentoestoque.linhas if m["tipo"] == "SAIDA"] == []


# -------------------------------------------------------------- validações ----
async def test_pagamento_que_nao_fecha_o_total_e_recusado(db, produto):
    with pytest.raises(HTTPException) as erro:
        await vendas.confirmar_venda(db, _venda(produto.id, "2", FormaPagamento.PIX, "10.00"))
    assert erro.value.status_code == 422
    assert "total do pedido" in erro.value.detail


async def test_desconto_entra_no_total_e_no_lancamento(db, produto):
    venda = VendaIn(
        itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("2"))],
        pagamentos=[PagamentoIn(forma=FormaPagamento.DINHEIRO, valor=Decimal("20.00"))],
        desconto=Decimal("4.00"),
    )
    pedido = await vendas.confirmar_venda(db, venda)
    assert pedido.total == Decimal("20.00")
    assert Decimal((await db.lancamentofinanceiro.find_many())[0]["valor"]) == Decimal("20.00")


async def test_pagamento_dividido_em_duas_formas(db, produto):
    venda = VendaIn(
        itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("3"))],
        pagamentos=[
            PagamentoIn(forma=FormaPagamento.PIX, valor=Decimal("20.00")),
            PagamentoIn(forma=FormaPagamento.DINHEIRO, valor=Decimal("16.00")),
        ],
    )
    pedido = await vendas.confirmar_venda(db, venda)
    assert len(pedido.pagamentos) == 2
    assert sum(p.valor for p in pedido.pagamentos) == Decimal("36.00")


async def test_item_precisa_ser_produto_ou_servico_nunca_os_dois(produto):
    with pytest.raises(ValueError, match="exatamente um"):
        ItemIn(produto_id=produto.id, servico_id="x", quantidade=Decimal("1"))
    with pytest.raises(ValueError, match="exatamente um"):
        ItemIn(quantidade=Decimal("1"))


async def test_preco_do_item_congela_no_momento_da_venda(db, produto):
    pedido = await vendas.confirmar_venda(
        db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00")
    )
    await catalogo.atualizar_produto(
        db,
        produto.id,
        ProdutoIn(nome="Espetinho de carne", preco=Decimal("15.00"), codigo_barras="7891000100103"),
    )
    # Reajustar o cardápio não reescreve venda de ontem.
    antigo = await vendas.obter_pedido(db, pedido.id)
    assert antigo.itens[0].preco_unitario == Decimal("12.00")
    assert antigo.total == Decimal("12.00")


# ------------------------------------------------------------ kanban/estoque --
async def test_cancelar_pedido_devolve_estoque_e_apaga_o_lancamento(db, prisma, produto):
    pedido = await vendas.confirmar_venda(
        db, _venda(produto.id, "4", FormaPagamento.PIX, "48.00")
    )
    assert Decimal((await catalogo.obter_produto_out(db, produto.id)).estoque_atual) == Decimal("6")

    cancelado = await vendas.mudar_status(db, pedido.id, StatusPedido.CANCELADO)

    assert cancelado.status is StatusPedido.CANCELADO
    assert Decimal((await catalogo.obter_produto_out(db, produto.id)).estoque_atual) == Decimal("10")
    assert await db.lancamentofinanceiro.find_many() == []
    # A devolução fica no extrato: o saldo voltou, mas com rastro.
    entradas = [m for m in prisma.movimentoestoque.linhas if m["tipo"] == "ENTRADA"]
    assert any("Cancelamento" in m["motivo"] for m in entradas)


async def test_transicao_invalida_no_kanban_e_recusada(db, produto):
    pedido = await vendas.confirmar_venda(
        db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00")
    )
    await vendas.mudar_status(db, pedido.id, StatusPedido.ENTREGUE)

    with pytest.raises(HTTPException) as erro:
        await vendas.mudar_status(db, pedido.id, StatusPedido.EM_PREPARO)
    assert erro.value.status_code == 409
    assert "Transição inválida" in erro.value.detail


async def test_kanban_agrupa_por_coluna(db, produto):
    p1 = await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    p2 = await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    await vendas.mudar_status(db, p2.id, StatusPedido.EM_PREPARO)

    quadro = await vendas.quadro_kanban(db)
    assert [p.id for p in quadro["ABERTO"]] == [p1.id]
    assert [p.id for p in quadro["EM_PREPARO"]] == [p2.id]
    assert quadro["PRONTO"] == []


async def test_numero_do_pedido_e_sequencial_por_empresa(db, prisma, produto):
    db_b = TenantDB(prisma, "tenant-b")
    produto_b = await catalogo.criar_produto(
        db_b, ProdutoIn(nome="Outro", preco=Decimal("5.00"), estoque_atual=Decimal("10"))
    )

    a1 = await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    a2 = await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    b1 = await vendas.confirmar_venda(db_b, _venda(produto_b.id, "1", FormaPagamento.PIX, "5.00"))

    assert (a1.numero, a2.numero) == (1, 2)
    # A empresa B começa do 1: a numeração é dela, não global.
    assert b1.numero == 1


# ------------------------------------------------------------------ estoque --
async def test_busca_por_codigo_de_barras_do_scanner(db, produto):
    achados = await catalogo.listar_produtos(db, codigo_barras="7891000100103")
    assert [p.id for p in achados] == [produto.id]
    assert await catalogo.listar_produtos(db, codigo_barras="0000000000000") == []


async def test_codigo_de_barras_repetido_na_mesma_empresa_e_recusado(db, produto):
    with pytest.raises(HTTPException) as erro:
        await catalogo.criar_produto(
            db, ProdutoIn(nome="Clone", preco=Decimal("1.00"), codigo_barras="7891000100103")
        )
    assert erro.value.status_code == 409


async def test_mesmo_codigo_de_barras_em_empresas_diferentes_convive(db, prisma, produto):
    db_b = TenantDB(prisma, "tenant-b")
    # Duas empresas podem vender o mesmo produto de prateleira.
    outro = await catalogo.criar_produto(
        db_b,
        ProdutoIn(nome="Espetinho", preco=Decimal("13.00"), codigo_barras="7891000100103"),
    )
    assert outro.id != produto.id


async def test_produto_sem_controle_de_estoque_nao_bloqueia_venda(db):
    p = await catalogo.criar_produto(
        db,
        ProdutoIn(nome="Café coado", preco=Decimal("3.00"), controla_estoque=False),
    )
    pedido = await vendas.confirmar_venda(db, _venda(p.id, "10", FormaPagamento.DINHEIRO, "30.00"))
    assert pedido.total == Decimal("30.00")
    assert await db.movimentoestoque.find_many() == []


async def test_alerta_de_estoque_minimo(db):
    baixo = await catalogo.criar_produto(
        db,
        ProdutoIn(
            nome="Carvão",
            preco=Decimal("20.00"),
            estoque_atual=Decimal("2"),
            estoque_minimo=Decimal("5"),
        ),
    )
    await catalogo.criar_produto(
        db,
        ProdutoIn(
            nome="Sal",
            preco=Decimal("4.00"),
            estoque_atual=Decimal("30"),
            estoque_minimo=Decimal("5"),
        ),
    )
    assert [p.id for p in await catalogo.produtos_abaixo_do_minimo(db)] == [baixo.id]


async def test_ajuste_manual_registra_motivo(db, produto):
    await catalogo.ajustar_estoque(db, produto.id, Decimal("-3"), "Perda por queda")
    atual = await catalogo.obter_produto_out(db, produto.id)
    assert Decimal(atual.estoque_atual) == Decimal("7")
    movimentos = await db.movimentoestoque.find_many(where={"motivo": "Perda por queda"})
    assert len(movimentos) == 1


async def test_editar_cadastro_nao_mexe_no_saldo(db, produto):
    await catalogo.atualizar_produto(
        db,
        produto.id,
        # Um estoque_atual no payload de edição é ignorado de propósito.
        ProdutoIn(nome="Espetinho", preco=Decimal("14.00"), estoque_atual=Decimal("999")),
    )
    atual = await catalogo.obter_produto_out(db, produto.id)
    assert Decimal(atual.estoque_atual) == Decimal("10")


# ---------------------------------------------------- isolamento entre empresas --
async def test_venda_nao_consegue_usar_produto_de_outra_empresa(db, prisma, produto):
    """O produto existe e o id é conhecido — mesmo assim a empresa B não o alcança."""
    db_b = TenantDB(prisma, "tenant-b")
    venda = VendaIn(
        itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("1"))],
        pagamentos=[PagamentoIn(forma=FormaPagamento.PIX, valor=Decimal("12.00"))],
    )
    with pytest.raises(HTTPException) as erro:
        await vendas.confirmar_venda(db_b, venda)
    assert erro.value.status_code == 404

    # E o estoque da empresa A ficou intacto.
    assert Decimal((await catalogo.obter_produto_out(db, produto.id)).estoque_atual) == Decimal("10")


async def test_pedido_de_uma_empresa_nao_aparece_para_a_outra(db, prisma, produto):
    db_b = TenantDB(prisma, "tenant-b")
    pedido = await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))

    assert await vendas.listar_pedidos(db_b) == []
    with pytest.raises(HTTPException) as erro:
        await vendas.obter_pedido(db_b, pedido.id)
    assert erro.value.status_code == 404


async def test_kanban_da_empresa_b_nao_mostra_pedido_da_empresa_a(db, prisma, produto):
    db_b = TenantDB(prisma, "tenant-b")
    await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    quadro = await vendas.quadro_kanban(db_b)
    assert all(coluna == [] for coluna in quadro.values())


async def test_lancamento_da_venda_fica_na_empresa_certa(db, prisma, produto):
    db_b = TenantDB(prisma, "tenant-b")
    await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    assert await db_b.lancamentofinanceiro.find_many() == []
    assert len(await db.lancamentofinanceiro.find_many()) == 1


async def test_cliente_de_outra_empresa_nao_pode_ser_usado_na_venda(db, prisma, produto, cliente):
    db_b = TenantDB(prisma, "tenant-b")
    produto_b = await catalogo.criar_produto(
        db_b, ProdutoIn(nome="Item B", preco=Decimal("10.00"), estoque_atual=Decimal("5"))
    )
    venda = VendaIn(
        cliente_id=cliente.id,  # cliente da empresa A
        itens=[ItemIn(produto_id=produto_b.id, quantidade=Decimal("1"))],
        pagamentos=[PagamentoIn(forma=FormaPagamento.FIADO, valor=Decimal("10.00"))],
    )
    with pytest.raises(HTTPException) as erro:
        await vendas.confirmar_venda(db_b, venda)
    assert erro.value.status_code == 404


async def test_categoria_vendas_e_criada_uma_vez_por_empresa(db, prisma, produto):
    await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    await vendas.confirmar_venda(db, _venda(produto.id, "1", FormaPagamento.PIX, "12.00"))
    categorias = await db.categoria.find_many()
    assert len(categorias) == 1

    db_b = TenantDB(prisma, "tenant-b")
    produto_b = await catalogo.criar_produto(
        db_b, ProdutoIn(nome="Item B", preco=Decimal("10.00"), estoque_atual=Decimal("5"))
    )
    await vendas.confirmar_venda(db_b, _venda(produto_b.id, "1", FormaPagamento.PIX, "10.00"))
    # Cada empresa tem a sua — categoria é dado de negócio, não configuração global.
    assert len(await db_b.categoria.find_many()) == 1
    assert len(prisma.categoria.linhas) == 2
