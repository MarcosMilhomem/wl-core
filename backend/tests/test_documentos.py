"""Documentos, marca e assinatura.

Critério de pronto da Fase 3: um orçamento sai assinado, com a logo do cliente, e chega
ao destinatário em menos de três toques. O teste que o plano nomeia — dois PDFs de
empresas diferentes com marcas diferentes a partir do mesmo template — está em
`test_mesmo_template_marcas_diferentes`.
"""
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.core.relogio import congelado_em
from app.core.tenancy import TenantDB
from app.modules.catalogo import service as catalogo
from app.modules.catalogo.schemas import ClienteIn
from app.modules.documentos import assinatura as sig
from app.modules.documentos import service as documentos
from app.modules.documentos.schemas import DocumentoIn, ItemDocumentoIn, TipoDocumento
from app.modules.documentos.template import Marca, brl, renderizar_html
from tests.fake_prisma import FakePrisma

EMPRESA_A = "tenant-a"
EMPRESA_B = "tenant-b"
USUARIO = "usuario-1"


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
async def db(prisma: FakePrisma) -> TenantDB:
    db = TenantDB(prisma, EMPRESA_A)
    await db.empresaconfig.create(
        data={
            "nomeExibicao": "Espetaria do Zé",
            "brandAccent": "#b4372c",
            "brandOnAccent": "#ffffff",
            "logoUrl": None,
        }
    )
    await prisma.usuario.create(
        data={
            "id": USUARIO,
            "email": "ze@espetaria.com",
            "nome": "José da Silva",
            "senhaHash": "x",
            "verificado": True,
        }
    )
    return db


@pytest.fixture
async def cliente(db: TenantDB):
    return await catalogo.criar_cliente(
        db, ClienteIn(nome="Maria Souza", telefone="(11) 98888-7777", documento="123.456.789-00")
    )


def _orcamento(cliente_id=None) -> DocumentoIn:
    return DocumentoIn(
        tipo=TipoDocumento.ORCAMENTO,
        titulo="Festa de aniversário",
        cliente_id=cliente_id,
        itens=[
            ItemDocumentoIn(nome="Espetinho de carne", quantidade=Decimal("50"),
                            preco_unitario=Decimal("12.00")),
            ItemDocumentoIn(nome="Taxa de serviço", preco_unitario=Decimal("150.00")),
        ],
        desconto=Decimal("50.00"),
        valido_ate=date(2026, 4, 30),
    )


# -------------------------------------------------- o teste que o plano nomeia --
async def test_mesmo_template_marcas_diferentes(db, prisma, cliente):
    """Duas empresas, um template, duas marcas — sem fork, sem `if empresa ==`."""
    db_b = TenantDB(prisma, EMPRESA_B)
    await db_b.empresaconfig.create(
        data={
            "nomeExibicao": "Oficina Central",
            "brandAccent": "#0b7077",
            "brandOnAccent": "#ffffff",
            "logoUrl": "https://exemplo.test/oficina.png",
        }
    )

    doc_a = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    doc_b = await documentos.criar_documento(db_b, _orcamento(), USUARIO)

    html_a = await documentos.renderizar(db, doc_a.id, prisma)
    html_b = await documentos.renderizar(db_b, doc_b.id, prisma)

    # A cor da marca entra no documento de cada uma.
    assert "#b4372c" in html_a and "#0b7077" not in html_a
    assert "#0b7077" in html_b and "#b4372c" not in html_b

    # O nome de exibição também.
    assert "Espetaria do Zé" in html_a
    assert "Oficina Central" in html_b

    # A logo, quando existe, vira <img>; quando não, viram iniciais — nunca fica vazio.
    assert "https://exemplo.test/oficina.png" in html_b
    assert 'class="marca iniciais"' in html_a
    assert ">EZ<" in html_a  # "Espetaria do Zé" → EZ

    # E os tokens fixos são os mesmos nos dois: só a marca muda.
    for token in ("#16181d", "#e3e5ea", "Instrument Sans"):
        assert token in html_a and token in html_b


async def test_trocar_a_marca_atualiza_documento_ja_emitido(db, prisma, cliente):
    """A marca é lida na renderização, não congelada na emissão."""
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    assert "#b4372c" in await documentos.renderizar(db, doc.id, prisma)

    cfg = await db.empresaconfig.find_first()
    await db.empresaconfig.update(where={"id": cfg.id}, data={"brandAccent": "#7a2ff2"})

    html = await documentos.renderizar(db, doc.id, prisma)
    assert "#7a2ff2" in html and "#b4372c" not in html


async def test_conteudo_congela_na_emissao(db, prisma, cliente):
    """O oposto da marca: renomear o cliente não reescreve o orçamento de ontem."""
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    await catalogo.atualizar_cliente(db, cliente.id, ClienteIn(nome="Maria S. Andrade"))

    html = await documentos.renderizar(db, doc.id, prisma)
    assert "Maria Souza" in html


# ------------------------------------------------------------------ assinatura --
async def test_orcamento_sai_assinado(db, prisma, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    assert doc.assinatura.assinado is False

    with congelado_em("2026-03-15T14:30:00"):
        assinado = await documentos.assinar(db, doc.id, USUARIO, prisma)

    assert assinado.assinatura.assinado is True
    assert assinado.assinatura.assinado_por == USUARIO
    assert len(assinado.assinatura.hash) == 64
    assert assinado.assinatura.codigo.count("-") == 2  # ABCD-EF12-3456

    html = await documentos.renderizar(db, doc.id, prisma)
    assert "José da Silva" in html
    assert "CONTA VERIFICADA" in html
    assert assinado.assinatura.hash in html


async def test_verificacao_acusa_conteudo_alterado_depois_de_assinar(db, prisma, cliente):
    """O ponto inteiro da assinatura: adulterar depois precisa aparecer."""
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    await documentos.assinar(db, doc.id, USUARIO, prisma)

    assert (await documentos.verificar_assinatura(db, doc.id)).valida is True

    # Alguém mexe no valor direto no banco, por fora do serviço.
    registro = prisma.documento.linhas[0]
    registro["conteudo"] = {**registro["conteudo"], "total": "1.00"}

    resultado = await documentos.verificar_assinatura(db, doc.id)
    assert resultado.valida is False
    assert "alterado" in resultado.motivo


async def test_verificacao_acusa_troca_de_autor(db, prisma, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    await documentos.assinar(db, doc.id, USUARIO, prisma)

    prisma.documento.linhas[0]["assinadoPor"] = "outro-usuario"
    assert (await documentos.verificar_assinatura(db, doc.id)).valida is False


async def test_documento_nao_assinado_nao_passa_na_verificacao(db, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    resultado = await documentos.verificar_assinatura(db, doc.id)
    assert resultado.valida is False
    assert resultado.motivo == "Documento não assinado"


async def test_conta_nao_verificada_nao_assina(db, prisma, cliente):
    await prisma.usuario.create(
        data={"id": "novato", "email": "n@x.com", "nome": "Novato", "senhaHash": "x",
              "verificado": False}
    )
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    with pytest.raises(HTTPException) as erro:
        await documentos.assinar(db, doc.id, "novato", prisma)
    assert erro.value.status_code == 403
    assert "verificada" in erro.value.detail


async def test_assinar_duas_vezes_e_recusado(db, prisma, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    await documentos.assinar(db, doc.id, USUARIO, prisma)
    with pytest.raises(HTTPException) as erro:
        await documentos.assinar(db, doc.id, USUARIO, prisma)
    assert erro.value.status_code == 409


def test_hash_e_estavel_e_sensivel():
    base = dict(
        tenant_id="t1",
        tipo="ORCAMENTO",
        numero=7,
        titulo="Festa",
        conteudo={"total": "100.00", "itens": [{"nome": "X"}]},
        assinado_por="u1",
        assinado_em=datetime(2026, 3, 15, 14, 30, tzinfo=timezone.utc),
    )
    h = sig.calcular_hash(**base)

    # Mesma entrada, mesmo hash — inclusive com as chaves em outra ordem.
    reordenado = {**base, "conteudo": {"itens": [{"nome": "X"}], "total": "100.00"}}
    assert sig.calcular_hash(**reordenado) == h

    # Qualquer campo diferente muda o hash.
    for campo, valor in (
        ("numero", 8),
        ("titulo", "Outra festa"),
        ("assinado_por", "u2"),
        ("tenant_id", "t2"),
        ("conteudo", {"total": "100.01", "itens": [{"nome": "X"}]}),
    ):
        assert sig.calcular_hash(**{**base, campo: valor}) != h


def test_codigo_curto_e_legivel():
    assert sig.codigo_curto("abcdef1234567890" + "0" * 48) == "ABCD-EF12-3456"


def test_precisao_de_persistencia_espelha_o_arredondamento_do_postgres():
    """Sem isto, o hash calculado em memória (microssegundos) nunca bateria com o
    valor lido de volta do banco (timestamp(3), milissegundos) — a verificação
    falharia sempre, mesmo sem nenhuma adulteração."""
    # Postgres arredonda para o milissegundo mais próximo, não trunca.
    assert sig.precisao_de_persistencia(
        datetime(2026, 3, 15, 14, 30, 0, 123_499, tzinfo=timezone.utc)
    ) == datetime(2026, 3, 15, 14, 30, 0, 123_000, tzinfo=timezone.utc)

    assert sig.precisao_de_persistencia(
        datetime(2026, 3, 15, 14, 30, 0, 123_500, tzinfo=timezone.utc)
    ) == datetime(2026, 3, 15, 14, 30, 0, 124_000, tzinfo=timezone.utc)


def test_precisao_de_persistencia_carrega_o_segundo_quando_arredonda_para_cima():
    # 999.6ms arredonda para 1000ms — não é um microsegundo válido, precisa virar o
    # segundo seguinte (e, em cascata, o minuto, se for o caso).
    assert sig.precisao_de_persistencia(
        datetime(2026, 3, 15, 14, 30, 59, 999_600, tzinfo=timezone.utc)
    ) == datetime(2026, 3, 15, 14, 31, 0, 0, tzinfo=timezone.utc)


def test_precisao_de_persistencia_e_idempotente():
    # Aplicar duas vezes não muda o resultado: importante porque `verificar()` lê o
    # valor já persistido (já arredondado) e não deve arredondar de novo para menos.
    uma_vez = sig.precisao_de_persistencia(
        datetime(2026, 3, 15, 14, 30, 0, 123_499, tzinfo=timezone.utc)
    )
    assert sig.precisao_de_persistencia(uma_vez) == uma_vez


# ------------------------------------------------------ formatação e template --
def test_moeda_sai_no_formato_brasileiro():
    # O design system é explícito: sempre com separador de milhar.
    assert brl(Decimal("1240")) == "R$ 1.240,00"
    assert brl(Decimal("0.5")) == "R$ 0,50"
    assert brl(Decimal("1234567.89")) == "R$ 1.234.567,89"
    assert brl(Decimal("-45.9")) == "-R$ 45,90"


def test_html_escapa_conteudo_do_usuario():
    """Nome de cliente é texto digitado: não pode virar HTML no documento."""
    html = renderizar_html(
        tipo="RECIBO",
        numero=1,
        titulo="Serviço",
        conteudo={
            "cliente": {"nome": "<script>alert(1)</script>"},
            "itens": [{"nome": "<b>item</b>", "quantidade": "1",
                       "preco_unitario": "10.00", "subtotal": "10.00"}],
            "total": "10.00",
        },
        marca=Marca(nome_exibicao="Empresa", accent="#000000", on_accent="#ffffff"),
        criado_em=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "<b>item</b>" not in html


def test_documento_sem_itens_nao_quebra_o_layout():
    html = renderizar_html(
        tipo="RECIBO",
        numero=1,
        titulo="Vazio",
        conteudo={"itens": [], "total": "0.00"},
        marca=Marca(nome_exibicao="Empresa", accent="#000000", on_accent="#ffffff"),
        criado_em=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    assert "Sem itens" in html


def test_quantidade_fracionada_mantem_as_casas():
    html = renderizar_html(
        tipo="RECIBO",
        numero=1,
        titulo="Peso",
        conteudo={
            "itens": [{"nome": "Picanha", "quantidade": "0.350",
                       "preco_unitario": "89.90", "subtotal": "31.47"}],
            "total": "31.47",
        },
        marca=Marca(nome_exibicao="Empresa", accent="#000000", on_accent="#ffffff"),
        criado_em=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    assert "0.350" in html or "0.35" in html


# --------------------------------------------------------------- regras de uso --
async def test_orcamento_sem_validade_e_recusado(cliente):
    # Orçamento sem prazo é proposta eterna.
    with pytest.raises(ValueError, match="valido_ate"):
        DocumentoIn(
            tipo=TipoDocumento.ORCAMENTO,
            titulo="X",
            itens=[ItemDocumentoIn(nome="Y", preco_unitario=Decimal("1"))],
        )


async def test_recibo_dispensa_validade(db):
    doc = await documentos.criar_documento(
        db,
        DocumentoIn(
            tipo=TipoDocumento.RECIBO,
            titulo="Serviço avulso",
            itens=[ItemDocumentoIn(nome="Conserto", preco_unitario=Decimal("200.00"))],
        ),
        USUARIO,
    )
    assert doc.valido_ate is None


async def test_numeracao_e_por_tipo_e_por_empresa(db, prisma, cliente):
    db_b = TenantDB(prisma, EMPRESA_B)
    await db_b.empresaconfig.create(data={"nomeExibicao": "Outra"})

    o1 = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    o2 = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    r1 = await documentos.criar_documento(
        db,
        DocumentoIn(tipo=TipoDocumento.RECIBO, titulo="R",
                    itens=[ItemDocumentoIn(nome="X", preco_unitario=Decimal("1"))]),
        USUARIO,
    )
    b1 = await documentos.criar_documento(db_b, _orcamento(), USUARIO)

    assert (o1.numero, o2.numero) == (1, 2)
    assert r1.numero == 1  # recibo tem numeração própria
    assert b1.numero == 1  # e a empresa B começa do 1


async def test_total_confere_com_itens_e_desconto(db, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    # 50 × 12,00 + 150,00 − 50,00
    assert doc.conteudo["subtotal"] == "750.00"
    assert doc.conteudo["total"] == "700.00"


async def test_desconto_maior_que_total_e_recusado(db):
    with pytest.raises(HTTPException) as erro:
        await documentos.criar_documento(
            db,
            DocumentoIn(
                tipo=TipoDocumento.RECIBO,
                titulo="X",
                itens=[ItemDocumentoIn(nome="Y", preco_unitario=Decimal("10.00"))],
                desconto=Decimal("99.00"),
            ),
            USUARIO,
        )
    assert erro.value.status_code == 422


# ----------------------------------------------------------- compartilhamento --
async def test_link_de_whatsapp_traz_a_mensagem_pronta(db, cliente):
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)
    share = await documentos.compartilhamento(db, doc.id, "https://app.test")

    assert share.telefone == "5511988887777"
    assert share.url_whatsapp.startswith("https://wa.me/5511988887777?text=")
    assert "Maria" in share.mensagem
    assert "R$ 700,00" in share.mensagem
    assert "Espetaria do Zé" in share.mensagem
    assert share.url_pdf in share.mensagem


async def test_cliente_sem_telefone_ainda_gera_link(db):
    sem_fone = await catalogo.criar_cliente(db, ClienteIn(nome="Anônimo"))
    doc = await documentos.criar_documento(db, _orcamento(sem_fone.id), USUARIO)
    share = await documentos.compartilhamento(db, doc.id, "https://app.test")
    # Sem número, o link abre o seletor de contato em vez de falhar.
    assert share.telefone is None
    assert share.url_whatsapp.startswith("https://wa.me/?text=")


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("(11) 98888-7777", "5511988887777"),
        ("11988887777", "5511988887777"),
        ("+55 11 98888-7777", "5511988887777"),
        ("5511988887777", "5511988887777"),
        ("1133334444", "551133334444"),
        ("", None),
        (None, None),
    ],
)
def test_normalizacao_de_telefone(entrada, esperado):
    assert documentos.normalizar_telefone_br(entrada) == esperado


# ---------------------------------------------------------- pedido e isolamento --
async def test_recibo_a_partir_do_pedido(db, prisma, cliente):
    from app.modules.catalogo.schemas import ProdutoIn
    from app.modules.vendas import service as vendas
    from app.modules.vendas.schemas import FormaPagamento, ItemIn, PagamentoIn, VendaIn

    produto = await catalogo.criar_produto(
        db, ProdutoIn(nome="Espetinho", preco=Decimal("12.00"), estoque_atual=Decimal("10"))
    )
    pedido = await vendas.confirmar_venda(
        db,
        VendaIn(
            cliente_id=cliente.id,
            itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("3"))],
            pagamentos=[PagamentoIn(forma=FormaPagamento.PIX, valor=Decimal("36.00"))],
        ),
    )

    from app.modules.documentos.schemas import DocumentoDePedidoIn

    doc = await documentos.criar_de_pedido(db, pedido.id, DocumentoDePedidoIn(), USUARIO)

    assert doc.tipo is TipoDocumento.RECIBO
    assert doc.pedido_id == pedido.id
    assert doc.conteudo["total"] == "36.00"
    assert doc.conteudo["itens"][0]["nome"] == "Espetinho"
    assert doc.conteudo["cliente"]["nome"] == "Maria Souza"


async def test_pedido_cancelado_nao_gera_documento(db, cliente):
    from app.modules.catalogo.schemas import ProdutoIn
    from app.modules.documentos.schemas import DocumentoDePedidoIn
    from app.modules.vendas import service as vendas
    from app.modules.vendas.schemas import (
        FormaPagamento,
        ItemIn,
        PagamentoIn,
        StatusPedido,
        VendaIn,
    )

    produto = await catalogo.criar_produto(
        db, ProdutoIn(nome="X", preco=Decimal("10.00"), estoque_atual=Decimal("5"))
    )
    pedido = await vendas.confirmar_venda(
        db,
        VendaIn(
            itens=[ItemIn(produto_id=produto.id, quantidade=Decimal("1"))],
            pagamentos=[PagamentoIn(forma=FormaPagamento.PIX, valor=Decimal("10.00"))],
        ),
    )
    await vendas.mudar_status(db, pedido.id, StatusPedido.CANCELADO)

    with pytest.raises(HTTPException) as erro:
        await documentos.criar_de_pedido(db, pedido.id, DocumentoDePedidoIn(), USUARIO)
    assert erro.value.status_code == 409


async def test_documento_de_outra_empresa_nao_e_alcancavel(db, prisma, cliente):
    db_b = TenantDB(prisma, EMPRESA_B)
    await db_b.empresaconfig.create(data={"nomeExibicao": "Outra"})
    doc = await documentos.criar_documento(db, _orcamento(cliente.id), USUARIO)

    with pytest.raises(HTTPException) as erro:
        await documentos.obter_documento(db_b, doc.id)
    assert erro.value.status_code == 404
    assert await documentos.listar_documentos(db_b) == []


async def test_cliente_de_outra_empresa_nao_entra_no_documento(db, prisma, cliente):
    db_b = TenantDB(prisma, EMPRESA_B)
    await db_b.empresaconfig.create(data={"nomeExibicao": "Outra"})
    with pytest.raises(HTTPException) as erro:
        await documentos.criar_documento(db_b, _orcamento(cliente.id), USUARIO)
    assert erro.value.status_code == 404
