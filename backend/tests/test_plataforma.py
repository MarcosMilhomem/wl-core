"""Administração do parque: onboarding, módulos, contrato, cobrança e auditoria.

O teste que mais importa deste arquivo é `test_plataforma_nao_alcanca_dado_de_negocio`:
ele prova que a promessa do ADR 0014 é estrutural, e não uma boa intenção.
"""
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.core.plataforma import (
    MODELOS_DE_NEGOCIO,
    AcessoDePlataformaNegado,
    PlataformaDB,
)
from app.core.relogio import congelado_em
from app.core.tenancy import TenantDB, TenantScopeError
from app.modules.plataforma import service as plataforma
from app.modules.plataforma.schemas import (
    ContratoIn,
    NovoClienteIn,
    PlanoIn,
    SituacaoEmpresa,
    StatusCobranca,
)
from tests.fake_prisma import FakePrisma

ADMIN = "admin-plataforma"


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
async def db(prisma: FakePrisma) -> PlataformaDB:
    await prisma.usuario.create(
        data={
            "id": ADMIN,
            "email": "eu@gestaomais.com",
            "nome": "Marcos",
            "senhaHash": "x",
            "plataformaAdmin": True,
        }
    )
    return PlataformaDB(prisma)


@pytest.fixture
async def plano_base(db: PlataformaDB):
    return await plataforma.criar_plano(
        db,
        PlanoIn(
            nome="Base",
            mensalidade=Decimal("150.00"),
            setup=Decimal("3000.00"),
            modulos=["catalogo", "vendas", "financeiro", "documentos"],
        ),
    )


def _cliente(nome="Espetaria do Zé", email="ze@espetaria.com", **kw) -> NovoClienteIn:
    return NovoClienteIn(
        nome_empresa=nome,
        nome_responsavel="José da Silva",
        email_responsavel=email,
        senha_provisoria="senha-provisoria",
        brand_accent="#b4372c",
        **kw,
    )


# ------------------------------------------- a promessa central do ADR 0014 --
async def test_plataforma_nao_alcanca_dado_de_negocio(db):
    """O fornecedor administra as empresas; não lê o negócio delas."""
    for modelo in ("produto", "pedido", "lancamentofinanceiro", "cliente", "documento"):
        with pytest.raises(AcessoDePlataformaNegado, match="dado de negócio"):
            getattr(db, modelo)


def test_todo_modelo_de_negocio_esta_barrado_na_plataforma():
    """Guarda contra o esquecimento: modelo de negócio novo precisa entrar na lista."""
    import pathlib
    import re

    from app.core.tenancy import MODELOS_PLATAFORMA, TENANT_SCOPED_MODELS

    schema = (pathlib.Path(__file__).parents[1] / "prisma" / "schema.prisma").read_text("utf-8")
    blocos = re.findall(r"^model\s+(\w+)\s*\{(.*?)^\}", schema, re.MULTILINE | re.DOTALL)
    com_tenant = {n.lower() for n, corpo in blocos if "tenant_id" in corpo}

    # Tudo que é do cliente e não é administração precisa estar barrado.
    administracao = MODELOS_PLATAFORMA | {"empresaconfig", "empresamodulo", "assinatura", "cobranca"}
    devem_estar_barrados = (com_tenant & TENANT_SCOPED_MODELS) - administracao
    assert devem_estar_barrados <= MODELOS_DE_NEGOCIO, (
        f"modelos de negócio sem barreira na plataforma: "
        f"{sorted(devem_estar_barrados - MODELOS_DE_NEGOCIO)}"
    )


async def test_tenant_db_nao_alcanca_o_log_da_plataforma(prisma):
    """O inverso: o cliente não lê o registro de quem mexeu na conta dele."""
    tenant = TenantDB(prisma, "empresa-a")
    with pytest.raises(TenantScopeError, match="PlataformaDB"):
        tenant.logplataforma


async def test_modelo_nao_declarado_e_recusado_na_plataforma(db):
    with pytest.raises(AcessoDePlataformaNegado, match="MODELOS_ADMINISTRACAO"):
        db.tabela_inventada


# ------------------------------------------------ onboarding (critério de pronto) --
async def test_cliente_novo_nasce_completo_em_um_pedido(db, prisma, plano_base):
    conta = await plataforma.criar_cliente(
        db, _cliente(plano_id=plano_base.id, situacao=SituacaoEmpresa.ATIVA), ADMIN
    )

    assert conta.nome_empresa == "Espetaria do Zé"
    assert conta.situacao is SituacaoEmpresa.ATIVA
    assert conta.modulos_ativos == ["catalogo", "documentos", "financeiro", "vendas"]

    # dono com papel de PROPRIETARIO
    vinculo = prisma.usuarioempresa.linhas[0]
    assert vinculo["papel"] == "PROPRIETARIO"
    assert vinculo["empresaId"] == conta.empresa_id

    # marca já aplicada
    config = prisma.empresaconfig.linhas[0]
    assert config["brandAccent"] == "#b4372c"
    assert config["nomeExibicao"] == "Espetaria do Zé"

    # contrato criado a partir do plano
    assinatura = prisma.assinatura.linhas[0]
    assert Decimal(assinatura["mensalidade"]) == Decimal("150.00")

    # e a senha não ficou em texto puro
    usuario = prisma.usuario.linhas[-1]
    assert usuario["senhaHash"] != "senha-provisoria"


async def test_modulos_fora_do_plano_nascem_desligados_mas_visiveis(db, plano_base):
    """Linha desligada, e não ausente: a tela mostra o que dá para vender depois."""
    conta = await plataforma.criar_cliente(db, _cliente(modulos=["catalogo", "vendas"]), ADMIN)
    assert conta.modulos_ativos == ["catalogo", "vendas"]

    empresa = await plataforma.obter_empresa(db, conta.empresa_id)
    assert empresa.modulos_ativos == ["catalogo", "vendas"]

    linhas = await db.empresamodulo.find_many(where={"tenantId": conta.empresa_id})
    assert len(linhas) == 4  # todos os módulos da base têm linha
    assert {l["modulo"]: l["ativo"] for l in linhas}["financeiro"] is False


async def test_mensalidade_pode_divergir_do_plano(db, plano_base):
    conta = await plataforma.criar_cliente(
        db, _cliente(plano_id=plano_base.id, mensalidade=Decimal("120.00")), ADMIN
    )
    empresa = await plataforma.obter_empresa(db, conta.empresa_id)
    assert empresa.mensalidade == Decimal("120.00")


async def test_email_repetido_e_recusado(db):
    await plataforma.criar_cliente(db, _cliente(), ADMIN)
    with pytest.raises(HTTPException) as erro:
        await plataforma.criar_cliente(db, _cliente(nome="Outra"), ADMIN)
    assert erro.value.status_code == 409


async def test_modulo_inexistente_no_onboarding_e_recusado(db):
    with pytest.raises(HTTPException) as erro:
        await plataforma.criar_cliente(db, _cliente(modulos=["catalogo", "erp"]), ADMIN)
    assert erro.value.status_code == 422
    assert "erp" in erro.value.detail


# ------------------------------------------------------------------ empresas ----
async def test_listagem_mostra_o_parque_sem_dado_de_negocio(db, plano_base):
    await plataforma.criar_cliente(db, _cliente(plano_id=plano_base.id), ADMIN)
    await plataforma.criar_cliente(
        db, _cliente(nome="Oficina", email="oficina@x.com"), ADMIN
    )

    empresas = await plataforma.listar_empresas(db)
    assert len(empresas) == 2
    campos = set(empresas[0].model_dump())
    # Nada de faturamento, pedidos ou clientes do cliente.
    assert not campos & {"receita", "pedidos", "faturamento", "clientes"}


async def test_filtro_por_situacao_e_busca(db):
    await plataforma.criar_cliente(
        db, _cliente(situacao=SituacaoEmpresa.ATIVA), ADMIN
    )
    await plataforma.criar_cliente(
        db, _cliente(nome="Oficina Central", email="of@x.com"), ADMIN
    )

    assert len(await plataforma.listar_empresas(db, situacao=SituacaoEmpresa.ATIVA)) == 1
    assert len(await plataforma.listar_empresas(db, situacao=SituacaoEmpresa.TESTE)) == 1
    assert len(await plataforma.listar_empresas(db, busca="oficina")) == 1


async def test_suspender_empresa_desativa_o_acesso(db):
    conta = await plataforma.criar_cliente(db, _cliente(), ADMIN)
    empresa = await plataforma.alterar_situacao(
        db, conta.empresa_id, SituacaoEmpresa.SUSPENSA, "falta de pagamento", ADMIN
    )
    assert empresa.situacao is SituacaoEmpresa.SUSPENSA
    assert empresa.ativa is False


async def test_inadimplente_continua_acessando(db):
    """Devendo não é motivo para perder o acesso aos próprios dados de imediato."""
    conta = await plataforma.criar_cliente(db, _cliente(), ADMIN)
    empresa = await plataforma.alterar_situacao(
        db, conta.empresa_id, SituacaoEmpresa.INADIMPLENTE, None, ADMIN
    )
    assert empresa.ativa is True


async def test_ligar_modulo_pelo_fornecedor(db):
    conta = await plataforma.criar_cliente(db, _cliente(modulos=["catalogo"]), ADMIN)
    ativos = await plataforma.alterar_modulo(db, conta.empresa_id, "financeiro", True, ADMIN)
    assert ativos == ["catalogo", "financeiro"]


async def test_definir_contrato_depois_do_cadastro(db, plano_base):
    conta = await plataforma.criar_cliente(db, _cliente(), ADMIN)
    empresa = await plataforma.definir_contrato(
        db,
        conta.empresa_id,
        ContratoIn(plano_id=plano_base.id, mensalidade=Decimal("180.00"), dia_vencimento=5),
        ADMIN,
    )
    assert empresa.plano == "Base"
    assert empresa.mensalidade == Decimal("180.00")


# ----------------------------------------------------------------- cobranças ----
@pytest.fixture
async def empresa_ativa(db, plano_base):
    return await plataforma.criar_cliente(
        db, _cliente(plano_id=plano_base.id, situacao=SituacaoEmpresa.ATIVA), ADMIN
    )


async def test_geracao_de_cobranca_e_idempotente(db, empresa_ativa):
    with congelado_em("2026-03-01"):
        primeira = await plataforma.gerar_cobrancas(db, None, ADMIN)
        segunda = await plataforma.gerar_cobrancas(db, None, ADMIN)

    assert (primeira.competencia, primeira.geradas) == ("2026-03", 1)
    assert segunda.geradas == 0  # mesmo desenho da recorrência (ADR 0008)
    assert len(await plataforma.listar_cobrancas(db)) == 1


async def test_cobranca_usa_o_dia_de_vencimento_do_contrato(db, plano_base):
    await plataforma.criar_cliente(
        db,
        _cliente(plano_id=plano_base.id, situacao=SituacaoEmpresa.ATIVA, dia_vencimento=5),
        ADMIN,
    )
    await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)
    cobranca = (await plataforma.listar_cobrancas(db))[0]
    assert cobranca.vencimento.date() == date(2026, 3, 5)


async def test_empresa_em_teste_nao_e_cobrada(db, plano_base):
    await plataforma.criar_cliente(db, _cliente(plano_id=plano_base.id), ADMIN)  # TESTE
    saida = await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)
    assert saida.geradas == 0
    assert saida.puladas == 1


async def test_empresa_cancelada_nao_e_cobrada(db, empresa_ativa):
    await plataforma.alterar_situacao(
        db, empresa_ativa.empresa_id, SituacaoEmpresa.CANCELADA, "pediu cancelamento", ADMIN
    )
    assert (await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)).geradas == 0


async def test_vencimento_move_a_empresa_para_inadimplente(db, empresa_ativa):
    await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)

    with congelado_em("2026-04-20"):
        marcadas = await plataforma.marcar_vencidas(db, ADMIN)

    assert marcadas == 1
    empresa = await plataforma.obter_empresa(db, empresa_ativa.empresa_id)
    assert empresa.situacao is SituacaoEmpresa.INADIMPLENTE


async def test_quitar_tudo_devolve_a_empresa_para_ativa(db, empresa_ativa):
    await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)
    with congelado_em("2026-04-20"):
        await plataforma.marcar_vencidas(db, ADMIN)

    cobranca = (await plataforma.listar_cobrancas(db))[0]
    baixada = await plataforma.baixar_cobranca(db, cobranca.id, ADMIN)

    assert baixada.status is StatusCobranca.PAGA
    empresa = await plataforma.obter_empresa(db, empresa_ativa.empresa_id)
    # Pagou, voltou — sem ninguém lembrar de reativar na mão.
    assert empresa.situacao is SituacaoEmpresa.ATIVA


async def test_baixar_duas_vezes_e_recusado(db, empresa_ativa):
    await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)
    cobranca = (await plataforma.listar_cobrancas(db))[0]
    await plataforma.baixar_cobranca(db, cobranca.id, ADMIN)
    with pytest.raises(HTTPException) as erro:
        await plataforma.baixar_cobranca(db, cobranca.id, ADMIN)
    assert erro.value.status_code == 409


# -------------------------------------------------------------------- visão ----
async def test_panorama_soma_o_parque(db, plano_base):
    await plataforma.criar_cliente(
        db, _cliente(plano_id=plano_base.id, situacao=SituacaoEmpresa.ATIVA), ADMIN
    )
    await plataforma.criar_cliente(
        db,
        _cliente(nome="Oficina", email="of@x.com", plano_id=plano_base.id,
                 situacao=SituacaoEmpresa.ATIVA, mensalidade=Decimal("200.00")),
        ADMIN,
    )
    await plataforma.criar_cliente(db, _cliente(nome="Teste", email="t@x.com"), ADMIN)

    p = await plataforma.panorama(db)
    assert p.empresas == 3
    assert p.ativas == 2
    assert p.em_teste == 1
    assert p.receita_mensal_contratada == Decimal("350.00")  # 150 + 200, teste não conta


async def test_panorama_conta_o_que_esta_em_aberto(db, empresa_ativa):
    await plataforma.gerar_cobrancas(db, "2026-03", ADMIN)
    p = await plataforma.panorama(db)
    assert p.cobrancas_abertas == 1
    assert p.valor_em_aberto == Decimal("150.00")


# ---------------------------------------------------------------- auditoria ----
async def test_toda_acao_administrativa_deixa_rastro(db, plano_base):
    conta = await plataforma.criar_cliente(db, _cliente(plano_id=plano_base.id), ADMIN)
    await plataforma.alterar_modulo(db, conta.empresa_id, "financeiro", False, ADMIN)
    await plataforma.alterar_situacao(
        db, conta.empresa_id, SituacaoEmpresa.ATIVA, "contrato assinado", ADMIN
    )

    logs = await plataforma.listar_logs(db, conta.empresa_id)
    acoes = [l.acao for l in logs]
    assert "EMPRESA_CRIADA" in acoes
    assert "MODULO_ALTERADO" in acoes
    assert "EMPRESA_SITUACAO_ALTERADA" in acoes
    assert all(l.autor == "Marcos" for l in logs)

    situacao = next(l for l in logs if l.acao == "EMPRESA_SITUACAO_ALTERADA")
    assert situacao.detalhe["motivo"] == "contrato assinado"


async def test_log_filtra_por_empresa(db):
    a = await plataforma.criar_cliente(db, _cliente(), ADMIN)
    await plataforma.criar_cliente(db, _cliente(nome="Outra", email="o@x.com"), ADMIN)

    logs = await plataforma.listar_logs(db, a.empresa_id)
    assert {l.tenant_id for l in logs} == {a.empresa_id}


# ------------------------------------------------------------------- planos ----
async def test_plano_com_modulo_inexistente_e_recusado(db):
    with pytest.raises(HTTPException) as erro:
        await plataforma.criar_plano(
            db, PlanoIn(nome="Turbo", mensalidade=Decimal("500"), modulos=["catalogo", "erp"])
        )
    assert erro.value.status_code == 422


async def test_plano_repetido_e_recusado(db, plano_base):
    with pytest.raises(HTTPException) as erro:
        await plataforma.criar_plano(db, PlanoIn(nome="Base", mensalidade=Decimal("1")))
    assert erro.value.status_code == 409
