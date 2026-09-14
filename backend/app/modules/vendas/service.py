"""Vendas e PDV.

A regra que dá nome à fase: confirmar uma venda baixa o estoque e cria o lançamento
financeiro **na mesma transação**. Não existe estado intermediário em que a venda
está fechada e o estoque ainda não baixou — se qualquer passo falhar, nada aconteceu.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status

from app.core.tenancy import TenantDB
from app.modules.catalogo import service as catalogo
from app.modules.vendas.schemas import (
    FormaPagamento,
    ItemOut,
    PagamentoOut,
    PedidoOut,
    StatusPedido,
    VendaIn,
)

CATEGORIA_VENDAS = "Vendas"

#: Transições permitidas no Kanban. Qualquer outra é recusada — o quadro não aceita
#: arrastar um pedido entregue de volta para preparo.
TRANSICOES: dict[StatusPedido, set[StatusPedido]] = {
    StatusPedido.RASCUNHO: {StatusPedido.ABERTO, StatusPedido.CANCELADO},
    StatusPedido.ABERTO: {StatusPedido.EM_PREPARO, StatusPedido.ENTREGUE, StatusPedido.CANCELADO},
    StatusPedido.EM_PREPARO: {StatusPedido.PRONTO, StatusPedido.CANCELADO},
    StatusPedido.PRONTO: {StatusPedido.ENTREGUE, StatusPedido.CANCELADO},
    StatusPedido.ENTREGUE: set(),
    StatusPedido.CANCELADO: set(),
}

CENTAVO = Decimal("0.01")


def _pedido_out(p) -> PedidoOut:
    return PedidoOut(
        id=p.id,
        numero=p.numero,
        cliente_id=p.clienteId,
        status=StatusPedido(p.status),
        desconto=p.desconto,
        total=p.total,
        observacao=p.observacao,
        criado_em=p.criadoEm,
        confirmado_em=p.confirmadoEm,
        itens=[
            ItemOut(
                id=i.id,
                produto_id=i.produtoId,
                servico_id=i.servicoId,
                nome=i.nome,
                preco_unitario=i.precoUnitario,
                quantidade=i.quantidade,
                subtotal=i.subtotal,
            )
            for i in (p.itens or [])
        ],
        pagamentos=[
            PagamentoOut(
                id=g.id, forma=FormaPagamento(g.forma), valor=g.valor, pago_em=g.pagoEm
            )
            for g in (p.pagamentos or [])
        ],
    )


async def _proximo_numero(db: TenantDB) -> int:
    """Numeração sequencial por empresa — o cliente precisa de 'pedido 42', não de UUID.

    Corrida entre dois caixas resulta em violação da unique (tenantId, numero) e o
    request falha inteiro; no volume de um pequeno negócio isso é raro e o retry é o
    próprio operador. Se virar problema, troca por sequence dedicada.
    """
    ultimo = await db.pedido.find_many(order={"numero": "desc"}, take=1)
    return (ultimo[0].numero + 1) if ultimo else 1


async def _resolver_itens(db: TenantDB, venda: VendaIn) -> list[dict]:
    """Congela nome e preço vindos do catálogo no momento da venda."""
    resolvidos: list[dict] = []
    for item in venda.itens:
        if item.produto_id:
            produto = await catalogo.obter_produto(db, item.produto_id)
            preco = Decimal(produto.preco)
            resolvidos.append(
                {
                    "produtoId": produto.id,
                    "servicoId": None,
                    "nome": produto.nome,
                    "precoUnitario": preco,
                    "quantidade": item.quantidade,
                    "subtotal": (preco * item.quantidade).quantize(CENTAVO),
                    "_controla_estoque": produto.controlaEstoque,
                }
            )
        else:
            servico = await catalogo.obter_servico(db, item.servico_id)  # type: ignore[arg-type]
            preco = Decimal(servico.preco)
            resolvidos.append(
                {
                    "produtoId": None,
                    "servicoId": servico.id,
                    "nome": servico.nome,
                    "precoUnitario": preco,
                    "quantidade": item.quantidade,
                    "subtotal": (preco * item.quantidade).quantize(CENTAVO),
                    "_controla_estoque": False,
                }
            )
    return resolvidos


async def _categoria_vendas(db: TenantDB) -> str:
    existente = await db.categoria.find_first(where={"nome": CATEGORIA_VENDAS, "tipo": "RECEITA"})
    if existente is not None:
        return existente.id
    criada = await db.categoria.create(
        data={"nome": CATEGORIA_VENDAS, "tipo": "RECEITA", "cor": "#1f7a4d"}
    )
    return criada.id


async def confirmar_venda(db: TenantDB, venda: VendaIn) -> PedidoOut:
    """Fecha a venda inteira: pedido, itens, baixa de estoque, pagamentos e lançamento.

    Tudo dentro de uma transação — o critério de pronto da Fase 1 é justamente que
    nenhum desses passos exija ação manual depois.
    """
    itens = await _resolver_itens(db, venda)
    bruto = sum((Decimal(i["subtotal"]) for i in itens), Decimal("0"))
    total = (bruto - venda.desconto).quantize(CENTAVO)
    if total < 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Desconto maior que o total")

    pago = sum((Decimal(p.valor) for p in venda.pagamentos), Decimal("0")).quantize(CENTAVO)
    if pago != total:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Pagamentos somam {pago}, total do pedido é {total}",
        )

    if venda.cliente_id:
        await catalogo.obter_cliente(db, venda.cliente_id)

    agora = datetime.now(timezone.utc)
    fiado = any(p.forma is FormaPagamento.FIADO for p in venda.pagamentos)

    async with db.transacao() as tx:
        pedido = await tx.pedido.create(
            data={
                "numero": await _proximo_numero(tx),
                "clienteId": venda.cliente_id,
                "status": StatusPedido.ABERTO.value,
                "desconto": venda.desconto,
                "total": total,
                "observacao": venda.observacao,
                "confirmadoEm": agora,
            }
        )

        for item in itens:
            controla = item.pop("_controla_estoque")
            await tx.itempedido.create(data={"pedidoId": pedido.id, **item})
            if controla:
                # Levanta 409 se faltar estoque — e a transação inteira volta atrás.
                await catalogo.ajustar_estoque(
                    tx,
                    produto_id=item["produtoId"],
                    quantidade=-Decimal(item["quantidade"]),
                    motivo=f"Venda do pedido {pedido.numero}",
                    pedido_id=pedido.id,
                )

        for pagamento in venda.pagamentos:
            await tx.pagamento.create(
                data={
                    "pedidoId": pedido.id,
                    "forma": pagamento.forma.value,
                    "valor": pagamento.valor,
                    # Fiado ainda não entrou no caixa: sem data de pagamento.
                    "pagoEm": None if pagamento.forma is FormaPagamento.FIADO else agora,
                }
            )

        await tx.lancamentofinanceiro.create(
            data={
                "categoriaId": await _categoria_vendas(tx),
                "pedidoId": pedido.id,
                "descricao": f"Venda {pedido.numero}",
                "valor": total,
                "tipo": "RECEITA",
                "data": agora,
                # Fiado vira receita a receber, não receita recebida.
                "pago": not fiado,
            }
        )

        completo = await tx.pedido.find_unique(
            where={"id": pedido.id}, include={"itens": True, "pagamentos": True}
        )

    return _pedido_out(completo)


async def listar_pedidos(db: TenantDB, status_filtro: StatusPedido | None = None) -> list[PedidoOut]:
    where: dict = {}
    if status_filtro:
        where["status"] = status_filtro.value
    linhas = await db.pedido.find_many(
        where=where, include={"itens": True, "pagamentos": True}, order={"numero": "desc"}
    )
    return [_pedido_out(p) for p in linhas]


async def obter_pedido(db: TenantDB, pedido_id: str) -> PedidoOut:
    p = await db.pedido.find_unique(
        where={"id": pedido_id}, include={"itens": True, "pagamentos": True}
    )
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado")
    return _pedido_out(p)


async def mudar_status(db: TenantDB, pedido_id: str, novo: StatusPedido) -> PedidoOut:
    """Movimento do Kanban. Cancelar devolve o estoque."""
    atual = await obter_pedido(db, pedido_id)
    if novo not in TRANSICOES[atual.status]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Transição inválida: {atual.status.value} para {novo.value}",
        )

    if novo is StatusPedido.CANCELADO:
        async with db.transacao() as tx:
            for item in atual.itens:
                if item.produto_id:
                    await catalogo.ajustar_estoque(
                        tx,
                        produto_id=item.produto_id,
                        quantidade=Decimal(item.quantidade),
                        motivo=f"Cancelamento do pedido {atual.numero}",
                        pedido_id=pedido_id,
                    )
            # O lançamento some junto: venda cancelada não é receita.
            await tx.lancamentofinanceiro.delete_many(where={"pedidoId": pedido_id})
            await tx.pedido.update(where={"id": pedido_id}, data={"status": novo.value})
    else:
        await db.pedido.update(where={"id": pedido_id}, data={"status": novo.value})

    return await obter_pedido(db, pedido_id)


async def quadro_kanban(db: TenantDB) -> dict[str, list[PedidoOut]]:
    """Fila de pedidos por coluna — portada da Espetaria."""
    colunas = [
        StatusPedido.ABERTO,
        StatusPedido.EM_PREPARO,
        StatusPedido.PRONTO,
        StatusPedido.ENTREGUE,
    ]
    pedidos = await db.pedido.find_many(
        where={"status": {"in": [c.value for c in colunas]}},
        include={"itens": True, "pagamentos": True},
        order={"numero": "asc"},
    )
    quadro: dict[str, list[PedidoOut]] = {c.value: [] for c in colunas}
    for p in pedidos:
        quadro[p.status].append(_pedido_out(p))
    return quadro
