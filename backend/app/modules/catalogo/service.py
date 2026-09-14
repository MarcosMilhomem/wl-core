"""Catálogo: clientes, produtos e serviços.

O estoque nunca é escrito direto — toda mudança de saldo passa por `ajustar_estoque`,
que grava o movimento junto. Saldo sem rastro é saldo que ninguém consegue auditar.
"""
from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status

from app.core.tenancy import TenantDB
from app.modules.catalogo.schemas import (
    ClienteIn,
    ClienteOut,
    ProdutoIn,
    ProdutoOut,
    ServicoIn,
    ServicoOut,
)


def _produto_out(p) -> ProdutoOut:
    return ProdutoOut(
        id=p.id,
        nome=p.nome,
        descricao=p.descricao,
        preco=p.preco,
        codigo_barras=p.codigoBarras,
        controla_estoque=p.controlaEstoque,
        estoque_atual=p.estoqueAtual,
        estoque_minimo=p.estoqueMinimo,
        ativo=p.ativo,
    )


def _servico_out(s) -> ServicoOut:
    return ServicoOut(
        id=s.id,
        nome=s.nome,
        descricao=s.descricao,
        preco=s.preco,
        duracao_minutos=s.duracaoMinutos,
        ativo=s.ativo,
    )


# ---------------------------------------------------------------- clientes ----
async def listar_clientes(db: TenantDB, busca: str | None = None) -> list[ClienteOut]:
    where: dict = {"ativo": True}
    if busca:
        where["nome"] = {"contains": busca, "mode": "insensitive"}
    linhas = await db.cliente.find_many(where=where, order={"nome": "asc"})
    return [ClienteOut.model_validate(c) for c in linhas]


async def criar_cliente(db: TenantDB, dados: ClienteIn) -> ClienteOut:
    return ClienteOut.model_validate(await db.cliente.create(data=dados.model_dump()))


async def obter_cliente(db: TenantDB, cliente_id: str) -> ClienteOut:
    c = await db.cliente.find_unique(where={"id": cliente_id})
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente não encontrado")
    return ClienteOut.model_validate(c)


async def atualizar_cliente(db: TenantDB, cliente_id: str, dados: ClienteIn) -> ClienteOut:
    await obter_cliente(db, cliente_id)
    return ClienteOut.model_validate(
        await db.cliente.update(where={"id": cliente_id}, data=dados.model_dump())
    )


async def arquivar_cliente(db: TenantDB, cliente_id: str) -> None:
    """Arquiva, não apaga: cliente some das buscas mas os pedidos dele continuam de pé."""
    await obter_cliente(db, cliente_id)
    await db.cliente.update(where={"id": cliente_id}, data={"ativo": False})


# ---------------------------------------------------------------- produtos ----
async def listar_produtos(
    db: TenantDB, busca: str | None = None, codigo_barras: str | None = None
) -> list[ProdutoOut]:
    where: dict = {"ativo": True}
    if codigo_barras:
        where["codigoBarras"] = codigo_barras
    elif busca:
        where["nome"] = {"contains": busca, "mode": "insensitive"}
    linhas = await db.produto.find_many(where=where, order={"nome": "asc"})
    return [_produto_out(p) for p in linhas]


async def criar_produto(db: TenantDB, dados: ProdutoIn) -> ProdutoOut:
    if dados.codigo_barras:
        existente = await db.produto.find_first(where={"codigoBarras": dados.codigo_barras})
        if existente is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Código de barras já usado por {existente.nome}",
            )
    criado = await db.produto.create(
        data={
            "nome": dados.nome,
            "descricao": dados.descricao,
            "preco": dados.preco,
            "codigoBarras": dados.codigo_barras,
            "controlaEstoque": dados.controla_estoque,
            "estoqueAtual": dados.estoque_atual,
            "estoqueMinimo": dados.estoque_minimo,
        }
    )
    if dados.estoque_atual > 0:
        # Saldo inicial também é movimento: o extrato começa do zero, não do meio.
        await db.movimentoestoque.create(
            data={
                "produtoId": criado.id,
                "tipo": "ENTRADA",
                "quantidade": dados.estoque_atual,
                "saldoApos": dados.estoque_atual,
                "motivo": "Saldo inicial do cadastro",
            }
        )
    return _produto_out(criado)


async def obter_produto(db: TenantDB, produto_id: str):
    p = await db.produto.find_unique(where={"id": produto_id})
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado")
    return p


async def obter_produto_out(db: TenantDB, produto_id: str) -> ProdutoOut:
    return _produto_out(await obter_produto(db, produto_id))


async def atualizar_produto(db: TenantDB, produto_id: str, dados: ProdutoIn) -> ProdutoOut:
    await obter_produto(db, produto_id)
    if dados.codigo_barras:
        outro = await db.produto.find_first(where={"codigoBarras": dados.codigo_barras})
        if outro is not None and outro.id != produto_id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Código de barras já usado")
    atualizado = await db.produto.update(
        where={"id": produto_id},
        data={
            "nome": dados.nome,
            "descricao": dados.descricao,
            "preco": dados.preco,
            "codigoBarras": dados.codigo_barras,
            "controlaEstoque": dados.controla_estoque,
            "estoqueMinimo": dados.estoque_minimo,
            # estoqueAtual fica de fora: saldo só muda por movimento, nunca por
            # edição de cadastro.
        },
    )
    return _produto_out(atualizado)


async def arquivar_produto(db: TenantDB, produto_id: str) -> None:
    await obter_produto(db, produto_id)
    await db.produto.update(where={"id": produto_id}, data={"ativo": False})


async def ajustar_estoque(
    db: TenantDB,
    produto_id: str,
    quantidade: Decimal,
    motivo: str,
    pedido_id: str | None = None,
) -> ProdutoOut:
    """Único caminho para mexer em saldo. Recusa deixar o estoque negativo."""
    produto = await obter_produto(db, produto_id)
    if not produto.controlaEstoque:
        return _produto_out(produto)

    saldo = Decimal(produto.estoqueAtual) + Decimal(quantidade)
    if saldo < 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Estoque insuficiente de {produto.nome}: "
            f"disponível {produto.estoqueAtual}, pedido {abs(quantidade)}",
        )

    atualizado = await db.produto.update(where={"id": produto_id}, data={"estoqueAtual": saldo})
    await db.movimentoestoque.create(
        data={
            "produtoId": produto_id,
            "pedidoId": pedido_id,
            "tipo": "ENTRADA" if quantidade > 0 else "SAIDA",
            "quantidade": abs(Decimal(quantidade)),
            "saldoApos": saldo,
            "motivo": motivo,
        }
    )
    return _produto_out(atualizado)


async def produtos_abaixo_do_minimo(db: TenantDB) -> list[ProdutoOut]:
    linhas = await db.produto.find_many(where={"ativo": True, "controlaEstoque": True})
    # Prisma não compara dois campos da mesma linha; filtramos em memória.
    # Aceitável no volume de um pequeno negócio.
    return [_produto_out(p) for p in linhas if Decimal(p.estoqueAtual) <= Decimal(p.estoqueMinimo)]


# ---------------------------------------------------------------- serviços ----
async def listar_servicos(db: TenantDB, busca: str | None = None) -> list[ServicoOut]:
    where: dict = {"ativo": True}
    if busca:
        where["nome"] = {"contains": busca, "mode": "insensitive"}
    linhas = await db.servico.find_many(where=where, order={"nome": "asc"})
    return [_servico_out(s) for s in linhas]


async def criar_servico(db: TenantDB, dados: ServicoIn) -> ServicoOut:
    criado = await db.servico.create(
        data={
            "nome": dados.nome,
            "descricao": dados.descricao,
            "preco": dados.preco,
            "duracaoMinutos": dados.duracao_minutos,
        }
    )
    return _servico_out(criado)


async def obter_servico(db: TenantDB, servico_id: str):
    s = await db.servico.find_unique(where={"id": servico_id})
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Serviço não encontrado")
    return s


async def obter_servico_out(db: TenantDB, servico_id: str) -> ServicoOut:
    return _servico_out(await obter_servico(db, servico_id))


async def atualizar_servico(db: TenantDB, servico_id: str, dados: ServicoIn) -> ServicoOut:
    await obter_servico(db, servico_id)
    atualizado = await db.servico.update(
        where={"id": servico_id},
        data={
            "nome": dados.nome,
            "descricao": dados.descricao,
            "preco": dados.preco,
            "duracaoMinutos": dados.duracao_minutos,
        },
    )
    return _servico_out(atualizado)


async def arquivar_servico(db: TenantDB, servico_id: str) -> None:
    await obter_servico(db, servico_id)
    await db.servico.update(where={"id": servico_id}, data={"ativo": False})
