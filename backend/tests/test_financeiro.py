"""Financeiro: categorias livres, lançamentos e materialização da recorrência.

Critério de pronto da Fase 2: um aluguel cadastrado como recorrente aparece sozinho no
mês seguinte, sem relançamento manual — provado avançando o relógio.
"""
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.core.relogio import congelado_em, hoje
from app.core.tenancy import TenantDB
from app.modules.financeiro import service as financeiro
from app.modules.financeiro.job import rodar as rodar_job
from app.modules.financeiro.recorrencia import Frequencia
from app.modules.financeiro.schemas import CategoriaIn, LancamentoIn, TipoLancamento
from app.modules.catalogo import service as catalogo
from app.modules.catalogo.schemas import ClienteIn, ProdutoIn
from app.modules.vendas import service as vendas
from app.modules.vendas.schemas import FormaPagamento, ItemIn, PagamentoIn, VendaIn
from tests.fake_prisma import FakePrisma

EMPRESA = "tenant-a"


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
def db(prisma: FakePrisma) -> TenantDB:
    return TenantDB(prisma, EMPRESA)


@pytest.fixture
async def aluguel(db: TenantDB):
    """Aluguel de R$ 1.500 lançado em 5/jan, recorrente todo mês."""
    with congelado_em("2026-01-05"):
        return await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao="Aluguel do ponto",
                valor=Decimal("1500.00"),
                tipo=TipoLancamento.DESPESA,
                data=date(2026, 1, 5),
                frequencia=Frequencia.MENSAL,
            ),
        )


# ------------------------------------------------------ o critério de pronto --
async def test_aluguel_recorrente_aparece_sozinho_no_mes_seguinte(db, aluguel):
    assert aluguel.proxima_ocorrencia.date() == date(2026, 2, 5)

    # Ainda em janeiro: nada a gerar.
    with congelado_em("2026-01-20"):
        assert (await financeiro.materializar_recorrencias(db)).geradas == 0
    assert len(await financeiro.listar_lancamentos(db)) == 1

    # O relógio avança para fevereiro e o lançamento aparece sem ninguém relançar.
    with congelado_em("2026-02-06"):
        saida = await financeiro.materializar_recorrencias(db)

    assert saida.geradas == 1
    lancamentos = await financeiro.listar_lancamentos(db)
    assert len(lancamentos) == 2

    novo = next(l for l in lancamentos if l.recorrencia_origem_id == aluguel.id)
    assert novo.data.date() == date(2026, 2, 5)
    assert novo.valor == Decimal("1500.00")
    assert novo.descricao == "Aluguel do ponto"
    assert novo.pago is False  # nasce em aberto: ninguém pagou ainda
    assert novo.frequencia is None  # ocorrência não é molde


async def test_job_rodando_duas_vezes_nao_duplica(db, prisma, aluguel):
    with congelado_em("2026-02-06"):
        primeira = await financeiro.materializar_recorrencias(db)
        segunda = await financeiro.materializar_recorrencias(db)
        terceira = await financeiro.materializar_recorrencias(db)

    assert primeira.geradas == 1
    # Idempotente: as execuções seguintes não têm o que fazer.
    assert (segunda.geradas, terceira.geradas) == (0, 0)
    assert len(await financeiro.listar_lancamentos(db)) == 2


async def test_exatamente_uma_ocorrencia_por_periodo(db, aluguel):
    """Nem duas no mesmo mês, nem pular mês quando o job fica dias sem rodar."""
    with congelado_em("2026-05-10"):
        saida = await financeiro.materializar_recorrencias(db)

    # Fevereiro, março, abril e maio: quatro ocorrências, uma por mês.
    assert saida.geradas == 4
    datas = sorted(l.data.date() for l in await financeiro.listar_lancamentos(db))
    assert datas == [
        date(2026, 1, 5),
        date(2026, 2, 5),
        date(2026, 3, 5),
        date(2026, 4, 5),
        date(2026, 5, 5),
    ]


async def test_job_que_ficou_meses_parado_recupera_sem_buracos(db, aluguel):
    with congelado_em("2026-03-07"):
        await financeiro.materializar_recorrencias(db)
    with congelado_em("2026-08-01"):
        await financeiro.materializar_recorrencias(db)

    datas = sorted(l.data.date() for l in await financeiro.listar_lancamentos(db))
    assert datas == [date(2026, m, 5) for m in range(1, 8)]


async def test_recorrencia_de_dia_31_nao_escorrega(db):
    with congelado_em("2026-01-31"):
        await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao="Assinatura",
                valor=Decimal("99.00"),
                tipo=TipoLancamento.DESPESA,
                data=date(2026, 1, 31),
                frequencia=Frequencia.MENSAL,
            ),
        )
    with congelado_em("2026-04-01"):
        await financeiro.materializar_recorrencias(db)

    datas = sorted(l.data.date() for l in await financeiro.listar_lancamentos(db))
    # Fevereiro encolhe, março volta ao 31 — não fica preso no 28.
    assert datas == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]


async def test_recorrencia_com_fim_para_de_gerar(db):
    with congelado_em("2026-01-10"):
        molde = await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao="Parcelamento em 3x",
                valor=Decimal("200.00"),
                tipo=TipoLancamento.DESPESA,
                data=date(2026, 1, 10),
                frequencia=Frequencia.MENSAL,
                recorrencia_ate=date(2026, 3, 10),
            ),
        )

    with congelado_em("2026-12-31"):
        saida = await financeiro.materializar_recorrencias(db)

    assert saida.geradas == 2  # fevereiro e março, e para
    depois = await financeiro.obter_lancamento(db, molde.id)
    assert depois.proxima_ocorrencia is None  # recorrência encerrada, não reagendada

    with congelado_em("2027-06-01"):
        assert (await financeiro.materializar_recorrencias(db)).geradas == 0


async def test_encerrar_recorrencia_manualmente(db, aluguel):
    with congelado_em("2026-02-06"):
        await financeiro.materializar_recorrencias(db)
        await financeiro.encerrar_recorrencia(db, aluguel.id)

    with congelado_em("2026-06-01"):
        assert (await financeiro.materializar_recorrencias(db)).geradas == 0

    # O que já foi gerado continua de pé — encerrar não apaga histórico.
    assert len(await financeiro.listar_lancamentos(db)) == 2


async def test_encerrar_o_que_nao_e_recorrente_e_recusado(db):
    avulso = await financeiro.criar_lancamento(
        db,
        LancamentoIn(
            descricao="Conserto da geladeira",
            valor=Decimal("340.00"),
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 1, 15),
        ),
    )
    with pytest.raises(HTTPException) as erro:
        await financeiro.encerrar_recorrencia(db, avulso.id)
    assert erro.value.status_code == 409


async def test_lancamento_avulso_nao_gera_nada(db):
    await financeiro.criar_lancamento(
        db,
        LancamentoIn(
            descricao="Conserto",
            valor=Decimal("340.00"),
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 1, 15),
        ),
    )
    with congelado_em("2027-01-01"):
        assert (await financeiro.materializar_recorrencias(db)).geradas == 0


# ----------------------------------------------------------------- categorias --
async def test_categoria_e_livre_por_empresa(db, prisma):
    db_b = TenantDB(prisma, "tenant-b")
    a = await financeiro.criar_categoria(
        db, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA, cor="#b4372c")
    )
    # A mesma palavra em outra empresa é outra categoria — plano de contas é do cliente.
    b = await financeiro.criar_categoria(
        db_b, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA)
    )
    assert a.id != b.id
    assert [c.id for c in await financeiro.listar_categorias(db)] == [a.id]


async def test_categoria_repetida_na_mesma_empresa_e_recusada(db):
    await financeiro.criar_categoria(db, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA))
    with pytest.raises(HTTPException) as erro:
        await financeiro.criar_categoria(
            db, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA)
        )
    assert erro.value.status_code == 409


async def test_mesmo_nome_em_tipos_diferentes_convive(db):
    # "Ajuste" pode ser receita e despesa ao mesmo tempo — são contas diferentes.
    await financeiro.criar_categoria(db, CategoriaIn(nome="Ajuste", tipo=TipoLancamento.RECEITA))
    await financeiro.criar_categoria(db, CategoriaIn(nome="Ajuste", tipo=TipoLancamento.DESPESA))
    assert len(await financeiro.listar_categorias(db)) == 2


async def test_cor_invalida_e_recusada():
    with pytest.raises(ValueError, match="hex"):
        CategoriaIn(nome="X", tipo=TipoLancamento.DESPESA, cor="vermelho; background: url(x)")


async def test_categoria_em_uso_nao_pode_ser_excluida(db):
    cat = await financeiro.criar_categoria(
        db, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA)
    )
    await financeiro.criar_lancamento(
        db,
        LancamentoIn(
            descricao="Carvão",
            valor=Decimal("80.00"),
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 1, 9),
            categoria_id=cat.id,
        ),
    )
    with pytest.raises(HTTPException) as erro:
        await financeiro.excluir_categoria(db, cat.id)
    assert erro.value.status_code == 409
    assert "1 lançamento" in erro.value.detail


async def test_categoria_de_tipo_errado_no_lancamento_e_recusada(db):
    receita = await financeiro.criar_categoria(
        db, CategoriaIn(nome="Vendas", tipo=TipoLancamento.RECEITA)
    )
    with pytest.raises(HTTPException) as erro:
        await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao="Compra",
                valor=Decimal("10.00"),
                tipo=TipoLancamento.DESPESA,
                data=date(2026, 1, 9),
                categoria_id=receita.id,
            ),
        )
    assert erro.value.status_code == 422


# --------------------------------------------------------------------- resumo --
async def test_resumo_soma_e_quebra_por_categoria(db):
    insumos = await financeiro.criar_categoria(
        db, CategoriaIn(nome="Insumos", tipo=TipoLancamento.DESPESA, cor="#b4372c")
    )
    vendas = await financeiro.criar_categoria(
        db, CategoriaIn(nome="Vendas", tipo=TipoLancamento.RECEITA, cor="#1f7a4d")
    )

    async def lancar(desc, valor, tipo, cat, dia, pago=True):
        await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao=desc,
                valor=Decimal(valor),
                tipo=tipo,
                data=date(2026, 3, dia),
                categoria_id=cat,
                pago=pago,
            ),
        )

    await lancar("Venda 1", "500.00", TipoLancamento.RECEITA, vendas.id, 2)
    await lancar("Venda 2", "300.00", TipoLancamento.RECEITA, vendas.id, 5)
    await lancar("Fiado", "200.00", TipoLancamento.RECEITA, vendas.id, 7, pago=False)
    await lancar("Carvão", "120.00", TipoLancamento.DESPESA, insumos.id, 3)
    await lancar("Conta de luz", "80.00", TipoLancamento.DESPESA, None, 4, pago=False)

    r = await financeiro.resumo(db, date(2026, 3, 1), date(2026, 3, 31))

    assert r.receitas == Decimal("1000.00")
    assert r.despesas == Decimal("200.00")
    assert r.saldo == Decimal("800.00")
    assert r.a_receber == Decimal("200.00")
    assert r.a_pagar == Decimal("80.00")

    # Ordenado por total, maior primeiro — é assim que o gráfico quer.
    assert [(l.categoria_nome, l.total) for l in r.por_categoria] == [
        ("Vendas", Decimal("1000.00")),
        ("Insumos", Decimal("120.00")),
        ("Sem categoria", Decimal("80.00")),
    ]
    assert r.por_categoria[0].cor == "#1f7a4d"


async def test_resumo_ignora_o_que_esta_fora_do_periodo(db):
    for dia, mes in ((28, 2), (5, 3), (2, 4)):
        await financeiro.criar_lancamento(
            db,
            LancamentoIn(
                descricao="X",
                valor=Decimal("10.00"),
                tipo=TipoLancamento.DESPESA,
                data=date(2026, mes, dia),
            ),
        )
    r = await financeiro.resumo(db, date(2026, 3, 1), date(2026, 3, 31))
    assert r.despesas == Decimal("10.00")


async def test_resumo_de_periodo_vazio(db):
    r = await financeiro.resumo(db, date(2026, 3, 1), date(2026, 3, 31))
    assert (r.receitas, r.despesas, r.saldo) == (Decimal("0"), Decimal("0"), Decimal("0"))
    assert r.por_categoria == []


# --------------------------------------------------------- isolamento e job ----
async def test_recorrencia_de_uma_empresa_nao_gera_na_outra(db, prisma, aluguel):
    db_b = TenantDB(prisma, "tenant-b")
    with congelado_em("2026-03-06"):
        await financeiro.materializar_recorrencias(db)
        assert (await financeiro.materializar_recorrencias(db_b)).geradas == 0

    assert await financeiro.listar_lancamentos(db_b) == []
    assert len(await financeiro.listar_lancamentos(db)) == 3


async def test_lancamento_de_outra_empresa_nao_e_alcancavel(db, prisma, aluguel):
    db_b = TenantDB(prisma, "tenant-b")
    with pytest.raises(HTTPException) as erro:
        await financeiro.obter_lancamento(db_b, aluguel.id)
    assert erro.value.status_code == 404


async def test_job_roda_so_para_quem_tem_o_modulo_ligado(db, prisma, aluguel):
    db_b = TenantDB(prisma, "tenant-b")
    await db_b.lancamentofinanceiro.create(
        data={
            "descricao": "Aluguel B",
            "valor": Decimal("900.00"),
            "tipo": "DESPESA",
            "data": financeiro._dt(date(2026, 1, 5)),
            "frequencia": "MENSAL",
            "diaAncora": 5,
            "proximaOcorrencia": financeiro._dt(date(2026, 2, 5)),
        }
    )
    # A empresa A tem financeiro; a B contratou só o catálogo.
    await db.empresamodulo.create(data={"modulo": "financeiro", "ativo": True})
    await db_b.empresamodulo.create(data={"modulo": "catalogo", "ativo": True})

    with congelado_em("2026-02-10"):
        resultado = await rodar_job(prisma)

    assert resultado.empresas == 1
    assert resultado.geradas == 1
    assert resultado.falhas == []
    assert await financeiro.listar_lancamentos(db_b) == [
        l for l in await financeiro.listar_lancamentos(db_b) if l.recorrencia_origem_id is None
    ]
    assert len(await financeiro.listar_lancamentos(db_b)) == 1  # nada foi gerado para B


async def test_job_usa_o_relogio_quando_nao_recebe_data(db, prisma, aluguel):
    await db.empresamodulo.create(data={"modulo": "financeiro", "ativo": True})
    with congelado_em("2026-04-09"):
        resultado = await rodar_job(prisma)
        assert resultado.ate == hoje()
    assert resultado.geradas == 3  # fev, mar, abr


async def test_lancamento_de_venda_nao_pode_ser_apagado_pelo_financeiro(db):
    lancamento = await db.lancamentofinanceiro.create(
        data={
            "descricao": "Venda 1",
            "valor": Decimal("36.00"),
            "tipo": "RECEITA",
            "data": financeiro._dt(date(2026, 1, 5)),
            "pedidoId": "pedido-qualquer",
        }
    )
    with pytest.raises(HTTPException) as erro:
        await financeiro.excluir_lancamento(db, lancamento.id)
    assert erro.value.status_code == 409
    assert "cancele o pedido" in erro.value.detail


# --------------------------------------------------------- painel de devedores --
async def test_devedores_agrupa_o_fiado_por_cliente(db):
    """Quem me deve: o dado nasce na venda fiado e o painel só o agrupa por cliente."""
    produto = await catalogo.criar_produto(
        db, ProdutoIn(nome="Espetinho", preco=Decimal("12.00"), estoque_atual=Decimal("50"))
    )
    joao = await catalogo.criar_cliente(db, ClienteIn(nome="João"))
    ana = await catalogo.criar_cliente(db, ClienteIn(nome="Ana", telefone="11988887777"))

    async def _fiado(cliente_id, qtd, valor):
        return await vendas.confirmar_venda(
            db,
            VendaIn(
                cliente_id=cliente_id,
                itens=[ItemIn(produto_id=produto.id, quantidade=Decimal(qtd))],
                pagamentos=[PagamentoIn(forma=FormaPagamento.FIADO, valor=Decimal(valor))],
            ),
        )

    await _fiado(joao.id, "1", "12.00")
    await _fiado(joao.id, "2", "24.00")
    await _fiado(ana.id, "1", "12.00")
    # venda paga à vista não é dívida — não deve aparecer entre os devedores.
    await vendas.confirmar_venda(
        db,
        VendaIn(
            itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("1"))],
            pagamentos=[PagamentoIn(forma=FormaPagamento.PIX, valor=Decimal("12.00"))],
        ),
    )

    lista = await financeiro.devedores(db)

    assert [d.cliente_nome for d in lista] == ["João", "Ana"]  # ordenado por total, maior primeiro
    joao_devedor = lista[0]
    assert joao_devedor.total == Decimal("36.00")
    assert len(joao_devedor.lancamentos) == 2
    assert lista[1].cliente_telefone == "11988887777"


async def test_devedores_some_da_lista_quando_quitado(db):
    """Quitar o lançamento (`PUT .../pago`) é o que tira o cliente da lista."""
    produto = await catalogo.criar_produto(
        db, ProdutoIn(nome="Espetinho", preco=Decimal("12.00"), estoque_atual=Decimal("50"))
    )
    joao = await catalogo.criar_cliente(db, ClienteIn(nome="João"))
    await vendas.confirmar_venda(
        db,
        VendaIn(
            cliente_id=joao.id,
            itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("1"))],
            pagamentos=[PagamentoIn(forma=FormaPagamento.FIADO, valor=Decimal("12.00"))],
        ),
    )
    assert len(await financeiro.devedores(db)) == 1

    [lancamento] = await financeiro.listar_lancamentos(db)
    await financeiro.marcar_pago(db, lancamento.id, True)

    assert await financeiro.devedores(db) == []


async def test_devedores_ignora_despesa_em_aberto(db):
    """'A pagar' não é 'a receber': uma despesa pendente não é ninguém devendo a mim."""
    await financeiro.criar_lancamento(
        db,
        LancamentoIn(
            descricao="Fornecedor",
            valor=Decimal("300.00"),
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 1, 5),
            pago=False,
        ),
    )
    assert await financeiro.devedores(db) == []
