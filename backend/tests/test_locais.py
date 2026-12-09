"""Locais de estoque (ADR 0028): saldo por depósito/loja, descida e entrada sem nota.

A regra que importa: o saldo do Produto é sempre a soma dos locais, e nada muda
nenhum dos dois sem deixar movimento.
"""
from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.tenancy import TenantDB
from app.modules.catalogo import service as catalogo
from app.modules.catalogo.schemas import ProdutoIn
from app.modules.locais import service as locais
from app.modules.locais.schemas import (
    AjusteLocalIn,
    EntradaIn,
    LocalIn,
    MotivoEntrada,
    TipoLocal,
    TransferenciaIn,
)
from tests.fake_prisma import FakePrisma


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
def db(prisma) -> TenantDB:
    return TenantDB(prisma, "tenant-a")


@pytest.fixture
def db_b(prisma) -> TenantDB:
    return TenantDB(prisma, "tenant-b")


@pytest.fixture
async def deposito(db):
    return await locais.criar_local(db, LocalIn(nome="Depósito", tipo=TipoLocal.DEPOSITO, unidade="rolo"))


@pytest.fixture
async def loja(db):
    return await locais.criar_local(db, LocalIn(nome="Loja Centro", tipo=TipoLocal.LOJA))


@pytest.fixture
async def tecido(db):
    return await catalogo.criar_produto(db, ProdutoIn(nome="Linho misto cru", preco=Decimal("26.50")))


def _entrada(tecido, local, qtd="5", motivo=MotivoEntrada.SEM_NOTA, **kw):
    return EntradaIn(produto_id=tecido.id, local_id=local.id, quantidade=Decimal(qtd), motivo=motivo, **kw)


async def _total(db, produto_id) -> Decimal:
    return Decimal((await catalogo.obter_produto(db, produto_id)).estoqueAtual)


async def test_entrada_soma_no_local_e_no_total(db, tecido, deposito):
    saldo = await locais.entrada(db, _entrada(tecido, deposito, onde_fica="Prateleira A2"))
    assert saldo.quantidade == 5
    assert saldo.onde_fica == "Prateleira A2"
    assert saldo.unidade == "rolo"
    assert await _total(db, tecido.id) == 5


async def test_entrada_grava_movimento_com_motivo_e_local(db, prisma, tecido, deposito):
    await locais.entrada(db, _entrada(tecido, deposito, motivo=MotivoEntrada.DEVOLUCAO))
    (mov,) = [m for m in prisma.movimentoestoque.linhas if m.localId == deposito.id]
    assert mov.motivo == "Devolução de cliente"
    assert mov.tipo == "ENTRADA"
    assert mov.saldoApos == 5


def test_motivo_outro_exige_detalhe(tecido=None):
    with pytest.raises(ValidationError, match="OUTRO exige detalhe"):
        EntradaIn(produto_id="p", local_id="l", quantidade=Decimal(1), motivo=MotivoEntrada.OUTRO)


async def test_motivo_outro_com_detalhe_vira_texto(db, prisma, tecido, deposito):
    await locais.entrada(db, _entrada(tecido, deposito, motivo=MotivoEntrada.OUTRO, detalhe="brinde do fornecedor"))
    assert prisma.movimentoestoque.linhas[-1].motivo == "Outro: brinde do fornecedor"


async def test_descida_move_entre_locais_sem_mudar_o_total(db, tecido, deposito, loja):
    await locais.entrada(db, _entrada(tecido, deposito, "5"))
    origem, destino = await locais.transferir(
        db, TransferenciaIn(produto_id=tecido.id, origem_id=deposito.id, destino_id=loja.id, quantidade=Decimal(2))
    )
    assert origem.quantidade == 3
    assert destino.quantidade == 2
    assert destino.unidade == "peça"
    assert await _total(db, tecido.id) == 5


async def test_descida_maior_que_o_saldo_e_recusada_sem_deixar_rastro(db, prisma, tecido, deposito, loja):
    await locais.entrada(db, _entrada(tecido, deposito, "1"))
    movimentos_antes = len(prisma.movimentoestoque.linhas)
    with pytest.raises(HTTPException) as erro:
        await locais.transferir(
            db, TransferenciaIn(produto_id=tecido.id, origem_id=deposito.id, destino_id=loja.id, quantidade=Decimal(3))
        )
    assert erro.value.status_code == 409
    assert len(prisma.movimentoestoque.linhas) == movimentos_antes
    saldos = {s.local_nome: s.quantidade for s in await locais.listar_saldos(db)}
    assert saldos == {"Depósito": 1}


def test_transferencia_para_o_mesmo_local_e_invalida():
    with pytest.raises(ValidationError, match="mesmo local"):
        TransferenciaIn(produto_id="p", origem_id="x", destino_id="x", quantidade=Decimal(1))


async def test_ajuste_negativo_tira_do_local_e_do_total(db, tecido, deposito):
    await locais.entrada(db, _entrada(tecido, deposito, "4"))
    saldo = await locais.ajustar(
        db,
        AjusteLocalIn(produto_id=tecido.id, local_id=deposito.id, quantidade=Decimal(-1), motivo=MotivoEntrada.CORRECAO),
    )
    assert saldo.quantidade == 3
    assert await _total(db, tecido.id) == 3


async def test_ajuste_nao_deixa_local_negativo(db, tecido, deposito):
    with pytest.raises(HTTPException) as erro:
        await locais.ajustar(
            db,
            AjusteLocalIn(produto_id=tecido.id, local_id=deposito.id, quantidade=Decimal(-1), motivo=MotivoEntrada.CORRECAO),
        )
    assert erro.value.status_code == 409


async def test_total_e_sempre_a_soma_dos_locais(db, tecido, deposito, loja):
    await locais.entrada(db, _entrada(tecido, deposito, "6"))
    await locais.entrada(db, _entrada(tecido, loja, "2"))
    await locais.transferir(
        db, TransferenciaIn(produto_id=tecido.id, origem_id=deposito.id, destino_id=loja.id, quantidade=Decimal(3))
    )
    await locais.ajustar(
        db, AjusteLocalIn(produto_id=tecido.id, local_id=loja.id, quantidade=Decimal(-1), motivo=MotivoEntrada.CORRECAO)
    )
    soma = sum(s.quantidade for s in await locais.listar_saldos(db))
    assert soma == await _total(db, tecido.id) == 7


async def test_produto_sem_controle_de_estoque_e_recusado(db, deposito):
    servico_vendido = await catalogo.criar_produto(
        db, ProdutoIn(nome="Corte sob medida", preco=Decimal(5), controla_estoque=False)
    )
    with pytest.raises(HTTPException) as erro:
        await locais.entrada(db, _entrada(servico_vendido, deposito))
    assert erro.value.status_code == 422


async def test_onde_fica_pode_ser_definido_antes_de_ter_saldo(db, tecido, deposito):
    saldo = await locais.definir_onde_fica(db, tecido.id, deposito.id, "Prateleira B1")
    assert saldo.onde_fica == "Prateleira B1"
    assert saldo.quantidade == 0


async def test_nome_de_local_repetido_e_recusado(db, deposito):
    with pytest.raises(HTTPException) as erro:
        await locais.criar_local(db, LocalIn(nome="Depósito"))
    assert erro.value.status_code == 409


async def test_outra_empresa_nao_ve_nem_usa_o_local(db, db_b, tecido, deposito):
    await locais.entrada(db, _entrada(tecido, deposito, "2"))
    assert await locais.listar_locais(db_b) == []
    assert await locais.listar_saldos(db_b) == []
    produto_b = await catalogo.criar_produto(db_b, ProdutoIn(nome="Tricoline", preco=Decimal(10)))
    with pytest.raises(HTTPException) as erro:
        await locais.entrada(db_b, _entrada(produto_b, deposito, "1"))
    assert erro.value.status_code == 404
