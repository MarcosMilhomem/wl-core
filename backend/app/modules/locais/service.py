"""Locais de estoque: depósito, loja, filial.

O saldo do Produto continua sendo o total da empresa, e o PDV e o catálogo seguem
lendo dele. `SaldoLocal` é o detalhe por local. As duas coisas só mudam por movimento,
e juntas, dentro de uma transação: descida mexe em dois locais e não mexe no total;
entrada e ajuste mexem no local e no total. Ver ADR 0028.
"""
from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status

from app.core.tenancy import TenantDB
from app.modules.locais.schemas import (
    ROTULO_MOTIVO,
    AjusteLocalIn,
    EntradaIn,
    LocalIn,
    LocalOut,
    SaldoOut,
    TransferenciaIn,
    _ComMotivo,
)


def _texto_motivo(dados: _ComMotivo) -> str:
    rotulo = ROTULO_MOTIVO[dados.motivo]
    detalhe = (dados.detalhe or "").strip()
    return f"{rotulo}: {detalhe}" if detalhe else rotulo


# ------------------------------------------------------------------ locais ----
async def listar_locais(db: TenantDB) -> list[LocalOut]:
    linhas = await db.localestoque.find_many(where={"ativo": True}, order={"nome": "asc"})
    return [LocalOut.model_validate(l) for l in linhas]


async def criar_local(db: TenantDB, dados: LocalIn) -> LocalOut:
    if await db.localestoque.find_first(where={"nome": dados.nome}) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Já existe um local chamado {dados.nome}")
    criado = await db.localestoque.create(
        data={"nome": dados.nome, "tipo": dados.tipo.value, "unidade": dados.unidade}
    )
    return LocalOut.model_validate(criado)


async def _local(db: TenantDB, local_id: str):
    local = await db.localestoque.find_unique(where={"id": local_id})
    if local is None or not local.ativo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Local não encontrado")
    return local


async def _produto(db: TenantDB, produto_id: str):
    p = await db.produto.find_unique(where={"id": produto_id})
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado")
    if not p.controlaEstoque:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"{p.nome} não controla estoque"
        )
    return p


async def _saldo(db: TenantDB, produto_id: str, local_id: str):
    return await db.saldolocal.find_first(where={"produtoId": produto_id, "localId": local_id})


# ------------------------------------------------------------------ saldos ----
async def listar_saldos(db: TenantDB, local_id: str | None = None) -> list[SaldoOut]:
    where: dict = {"localId": local_id} if local_id else {}
    saldos = await db.saldolocal.find_many(where=where)
    locais = {l.id: l for l in await db.localestoque.find_many()}
    produtos = {p.id: p for p in await db.produto.find_many(where={"ativo": True})}
    saida = [
        SaldoOut(
            produto_id=s.produtoId,
            produto_nome=produtos[s.produtoId].nome,
            local_id=s.localId,
            local_nome=locais[s.localId].nome,
            unidade=locais[s.localId].unidade,
            quantidade=Decimal(s.quantidade),
            onde_fica=s.ondeFica,
        )
        for s in saldos
        if s.produtoId in produtos and s.localId in locais
    ]
    return sorted(saida, key=lambda x: (x.local_nome, x.produto_nome))


async def _mover_no_local(
    db: TenantDB,
    produto,
    local,
    delta: Decimal,
    motivo: str,
    total_apos: Decimal,
    onde_fica: str | None = None,
) -> Decimal:
    """Muda o saldo de um local e grava o movimento. Recusa deixar o local negativo."""
    atual = await _saldo(db, produto.id, local.id)
    anterior = Decimal(atual.quantidade) if atual else Decimal(0)
    novo = anterior + delta
    if novo < 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Saldo insuficiente de {produto.nome} em {local.nome}: "
            f"tem {anterior}, pedido {abs(delta)}",
        )
    if atual is None:
        await db.saldolocal.create(
            data={
                "produtoId": produto.id,
                "localId": local.id,
                "quantidade": novo,
                "ondeFica": onde_fica,
            }
        )
    else:
        dados: dict = {"quantidade": novo}
        if onde_fica is not None:
            dados["ondeFica"] = onde_fica
        await db.saldolocal.update(where={"id": atual.id}, data=dados)
    await db.movimentoestoque.create(
        data={
            "produtoId": produto.id,
            "localId": local.id,
            "tipo": "ENTRADA" if delta > 0 else "SAIDA",
            "quantidade": abs(delta),
            "saldoApos": total_apos,  # sempre o total da empresa, como no catálogo
            "motivo": motivo,
        }
    )
    return novo


async def _mudar_total(db: TenantDB, produto, delta: Decimal) -> Decimal:
    total = Decimal(produto.estoqueAtual) + delta
    if total < 0:  # pragma: no cover - o local recusa antes
        raise HTTPException(status.HTTP_409_CONFLICT, f"Estoque total de {produto.nome} negativo")
    await db.produto.update(where={"id": produto.id}, data={"estoqueAtual": total})
    return total


async def entrada(db: TenantDB, dados: EntradaIn) -> SaldoOut:
    """Entrada sem nota: soma no local e no total."""
    async with db.transacao() as tx:
        produto = await _produto(tx, dados.produto_id)
        local = await _local(tx, dados.local_id)
        total = await _mudar_total(tx, produto, dados.quantidade)
        await _mover_no_local(
            tx, produto, local, dados.quantidade, _texto_motivo(dados), total, dados.onde_fica
        )
    return await _saldo_out(db, dados.produto_id, dados.local_id)


async def ajustar(db: TenantDB, dados: AjusteLocalIn) -> SaldoOut:
    """Correção num local (positiva ou negativa). Mexe no total junto."""
    async with db.transacao() as tx:
        produto = await _produto(tx, dados.produto_id)
        local = await _local(tx, dados.local_id)
        atual = await _saldo(tx, produto.id, local.id)
        anterior = Decimal(atual.quantidade) if atual else Decimal(0)
        if anterior + dados.quantidade < 0:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Saldo insuficiente de {produto.nome} em {local.nome}: "
                f"tem {anterior}, pedido {abs(dados.quantidade)}",
            )
        total = await _mudar_total(tx, produto, dados.quantidade)
        await _mover_no_local(tx, produto, local, dados.quantidade, _texto_motivo(dados), total)
    return await _saldo_out(db, dados.produto_id, dados.local_id)


async def transferir(db: TenantDB, dados: TransferenciaIn) -> list[SaldoOut]:
    """Descida ou envio: sai de um local, entra no outro, o total não muda."""
    async with db.transacao() as tx:
        produto = await _produto(tx, dados.produto_id)
        origem = await _local(tx, dados.origem_id)
        destino = await _local(tx, dados.destino_id)
        total = Decimal(produto.estoqueAtual)
        await _mover_no_local(
            tx, produto, origem, -dados.quantidade, f"Transferência para {destino.nome}", total
        )
        await _mover_no_local(
            tx, produto, destino, dados.quantidade, f"Transferência de {origem.nome}", total
        )
    return [
        await _saldo_out(db, dados.produto_id, dados.origem_id),
        await _saldo_out(db, dados.produto_id, dados.destino_id),
    ]


async def definir_onde_fica(
    db: TenantDB, produto_id: str, local_id: str, onde_fica: str | None
) -> SaldoOut:
    produto = await _produto(db, produto_id)
    local = await _local(db, local_id)
    atual = await _saldo(db, produto.id, local.id)
    if atual is None:
        await db.saldolocal.create(
            data={"produtoId": produto.id, "localId": local.id, "ondeFica": onde_fica}
        )
    else:
        await db.saldolocal.update(where={"id": atual.id}, data={"ondeFica": onde_fica})
    return await _saldo_out(db, produto_id, local_id)


async def _saldo_out(db: TenantDB, produto_id: str, local_id: str) -> SaldoOut:
    produto = await db.produto.find_unique(where={"id": produto_id})
    local = await db.localestoque.find_unique(where={"id": local_id})
    s = await _saldo(db, produto_id, local_id)
    return SaldoOut(
        produto_id=produto_id,
        produto_nome=produto.nome,
        local_id=local_id,
        local_nome=local.nome,
        unidade=local.unidade,
        quantidade=Decimal(s.quantidade) if s else Decimal(0),
        onde_fica=s.ondeFica if s else None,
    )
