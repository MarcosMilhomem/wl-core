"""Isolamento na camada de dados.

O fake não filtra nada por conta própria: tudo que passa aqui passa porque o TenantDB
reescreveu a query. É esse o ponto do arquivo.
"""
import pytest

from app.core.tenancy import (
    GLOBAL_MODELS,
    MODELOS_PLATAFORMA,
    TENANT_SCOPED_MODELS,
    RegistroForaDoTenant,
    TenantDB,
    TenantScopeError,
)
from tests.fake_prisma import FakePrisma

EMPRESA_A = "tenant-a"
EMPRESA_B = "tenant-b"


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


@pytest.fixture
def db_a(prisma: FakePrisma) -> TenantDB:
    return TenantDB(prisma, EMPRESA_A)


@pytest.fixture
def db_b(prisma: FakePrisma) -> TenantDB:
    return TenantDB(prisma, EMPRESA_B)


async def test_create_carimba_o_tenant_sem_o_chamador_pedir(db_a, prisma):
    await db_a.empresamodulo.create(data={"modulo": "vendas", "ativo": True})
    assert prisma.empresamodulo.linhas[0]["tenantId"] == EMPRESA_A


async def test_create_ignora_tenant_forjado_pelo_chamador(db_a, prisma):
    await db_a.empresamodulo.create(data={"modulo": "vendas", "tenantId": EMPRESA_B})
    # O carimbo é da sessão, não do payload: mandar tenant alheio não muda nada.
    assert prisma.empresamodulo.linhas[0]["tenantId"] == EMPRESA_A


async def test_find_many_nao_enxerga_dado_do_vizinho(db_a, db_b):
    await db_a.empresamodulo.create(data={"modulo": "vendas"})
    await db_b.empresamodulo.create(data={"modulo": "financeiro"})

    assert [m.modulo for m in await db_a.empresamodulo.find_many()] == ["vendas"]
    assert [m.modulo for m in await db_b.empresamodulo.find_many()] == ["financeiro"]


async def test_find_unique_por_id_alheio_devolve_nada(db_a, db_b):
    alheio = await db_b.empresamodulo.create(data={"modulo": "financeiro"})
    # Conhecer o id não basta: a leitura por chave vira find_first com tenant.
    assert await db_a.empresamodulo.find_unique(where={"id": alheio.id}) is None


async def test_update_de_registro_alheio_falha(db_a, db_b, prisma):
    alheio = await db_b.empresamodulo.create(data={"modulo": "financeiro", "ativo": True})
    with pytest.raises(RegistroForaDoTenant):
        await db_a.empresamodulo.update(where={"id": alheio.id}, data={"ativo": False})
    assert prisma.empresamodulo.linhas[0]["ativo"] is True


async def test_delete_de_registro_alheio_falha(db_a, db_b, prisma):
    alheio = await db_b.empresamodulo.create(data={"modulo": "financeiro"})
    with pytest.raises(RegistroForaDoTenant):
        await db_a.empresamodulo.delete(where={"id": alheio.id})
    assert len(prisma.empresamodulo.linhas) == 1


async def test_update_nao_permite_mudar_o_tenant_do_registro(db_a, prisma):
    reg = await db_a.empresamodulo.create(data={"modulo": "vendas"})
    await db_a.empresamodulo.update(where={"id": reg.id}, data={"tenantId": EMPRESA_B})
    assert prisma.empresamodulo.linhas[0]["tenantId"] == EMPRESA_A


async def test_delete_many_nao_alcanca_o_vizinho(db_a, db_b, prisma):
    await db_a.empresamodulo.create(data={"modulo": "vendas"})
    await db_b.empresamodulo.create(data={"modulo": "vendas"})
    assert await db_a.empresamodulo.delete_many() == 1
    assert prisma.empresamodulo.linhas[0]["tenantId"] == EMPRESA_B


async def test_where_com_tenant_de_outra_empresa_e_erro_de_programacao(db_a):
    with pytest.raises(TenantScopeError):
        await db_a.empresamodulo.find_many(where={"tenantId": EMPRESA_B})


async def test_modelo_nao_declarado_e_recusado(db_a):
    with pytest.raises(TenantScopeError, match="TENANT_SCOPED_MODELS"):
        db_a.notafiscal  # noqa: B018 — modelo de uma fase futura, ainda não declarado


async def test_modelo_global_exige_escape_hatch_explicito(db_a):
    with pytest.raises(TenantScopeError, match="raw"):
        db_a.usuario  # noqa: B018


async def test_tenant_db_sem_empresa_ativa_nao_existe(prisma):
    with pytest.raises(TenantScopeError):
        TenantDB(prisma, "")


def test_todo_modelo_do_schema_esta_classificado():
    """Guarda contra o esquecimento mais provável: criar modelo e não declarar o escopo."""
    import pathlib
    import re

    schema = (pathlib.Path(__file__).parents[1] / "prisma" / "schema.prisma").read_text("utf-8")
    modelos = {m.lower() for m in re.findall(r"^model\s+(\w+)", schema, re.MULTILINE)}
    nao_classificados = modelos - TENANT_SCOPED_MODELS - GLOBAL_MODELS - MODELOS_PLATAFORMA
    assert not nao_classificados, (
        f"modelos sem classificação de tenancy: {sorted(nao_classificados)} — "
        "declare em TENANT_SCOPED_MODELS ou em GLOBAL_MODELS"
    )


def test_modelo_com_tenant_id_no_schema_esta_declarado_como_scoped():
    """O inverso: se o schema tem `tenant_id`, a camada precisa saber disso."""
    import pathlib
    import re

    schema = (pathlib.Path(__file__).parents[1] / "prisma" / "schema.prisma").read_text("utf-8")
    blocos = re.findall(r"^model\s+(\w+)\s*\{(.*?)^\}", schema, re.MULTILINE | re.DOTALL)
    com_tenant = {nome.lower() for nome, corpo in blocos if "tenant_id" in corpo}
    # Um modelo com tenant_id ou é servido com escopo ao cliente, ou é administração
    # da plataforma. Não existe terceira opção — e é isso que este teste trava.
    classificados = TENANT_SCOPED_MODELS | MODELOS_PLATAFORMA
    assert com_tenant <= classificados, (
        f"tabelas com tenant_id sem classificação: {sorted(com_tenant - classificados)}"
    )
