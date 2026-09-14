"""Financeiro pela API, contra Postgres real.

O que só o banco prova: a unique `(tenantId, recorrenciaOrigemId, data)` barrando a
duplicata mesmo se dois jobs rodarem ao mesmo tempo, e a comparação de datas em SQL.
"""
import pytest

pytestmark = pytest.mark.integracao


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _empresa(api, email="dono@a.com", nome="Empresa A") -> str:
    r = await api.post(
        "/auth/registro",
        json={"nome": "Dono", "email": email, "senha": "senha-de-teste", "nome_empresa": nome},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


async def _aluguel(api, token):
    r = await api.post(
        "/financeiro/lancamentos",
        json={
            "descricao": "Aluguel do ponto",
            "valor": "1500.00",
            "tipo": "DESPESA",
            "data": "2026-01-05",
            "frequencia": "MENSAL",
        },
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_aluguel_recorrente_materializa_no_mes_seguinte(api):
    token = await _empresa(api)
    molde = await _aluguel(api, token)
    assert molde["proxima_ocorrencia"].startswith("2026-02-05")

    r = await api.post(
        "/financeiro/recorrencias/materializar",
        params={"ate": "2026-02-06"},
        headers=_auth(token),
    )
    assert r.json()["geradas"] == 1

    lancamentos = (await api.get("/financeiro/lancamentos", headers=_auth(token))).json()
    assert len(lancamentos) == 2
    gerado = next(l for l in lancamentos if l["recorrencia_origem_id"] == molde["id"])
    assert gerado["data"].startswith("2026-02-05")
    assert gerado["pago"] is False


async def test_materializar_duas_vezes_nao_duplica_no_banco(api):
    token = await _empresa(api)
    await _aluguel(api, token)

    primeira = await api.post(
        "/financeiro/recorrencias/materializar",
        params={"ate": "2026-04-06"},
        headers=_auth(token),
    )
    segunda = await api.post(
        "/financeiro/recorrencias/materializar",
        params={"ate": "2026-04-06"},
        headers=_auth(token),
    )
    assert primeira.json()["geradas"] == 3
    assert segunda.json()["geradas"] == 0

    lancamentos = (await api.get("/financeiro/lancamentos", headers=_auth(token))).json()
    assert len(lancamentos) == 4


async def test_unique_do_banco_barra_a_ocorrencia_duplicada(api):
    """Prova direta da constraint: tentar gravar a mesma ocorrência à mão falha."""
    import prisma.errors

    token = await _empresa(api)
    molde = await _aluguel(api, token)
    await api.post(
        "/financeiro/recorrencias/materializar",
        params={"ate": "2026-02-06"},
        headers=_auth(token),
    )

    from app.core.db import get_prisma

    prisma_cliente = get_prisma()
    gerado = await prisma_cliente.lancamentofinanceiro.find_first(
        where={"recorrenciaOrigemId": molde["id"]}
    )
    with pytest.raises(prisma.errors.UniqueViolationError):
        await prisma_cliente.lancamentofinanceiro.create(
            data={
                "tenantId": gerado.tenantId,
                "descricao": "duplicata",
                "valor": gerado.valor,
                "tipo": gerado.tipo,
                "data": gerado.data,
                "recorrenciaOrigemId": molde["id"],
            }
        )


async def test_lancamentos_avulsos_nao_colidem_entre_si(api):
    """A unique tem coluna anulável: dois avulsos na mesma data precisam conviver."""
    token = await _empresa(api)
    for descricao in ("Conserto", "Frete"):
        r = await api.post(
            "/financeiro/lancamentos",
            json={
                "descricao": descricao,
                "valor": "50.00",
                "tipo": "DESPESA",
                "data": "2026-01-15",
            },
            headers=_auth(token),
        )
        assert r.status_code == 201, r.text


async def test_resumo_por_categoria(api):
    token = await _empresa(api)
    cat = await api.post(
        "/financeiro/categorias",
        json={"nome": "Insumos", "tipo": "DESPESA", "cor": "#b4372c"},
        headers=_auth(token),
    )
    await api.post(
        "/financeiro/lancamentos",
        json={
            "descricao": "Carvão",
            "valor": "120.00",
            "tipo": "DESPESA",
            "data": "2026-03-03",
            "categoria_id": cat.json()["id"],
        },
        headers=_auth(token),
    )

    r = await api.get(
        "/financeiro/resumo",
        params={"inicio": "2026-03-01", "fim": "2026-03-31"},
        headers=_auth(token),
    )
    dados = r.json()
    assert float(dados["despesas"]) == 120.0
    assert dados["por_categoria"][0]["categoria_nome"] == "Insumos"
    assert dados["por_categoria"][0]["cor"] == "#b4372c"


async def test_venda_aparece_no_resumo_do_financeiro(api):
    """A ponte entre as fases 1 e 2: vender alimenta o financeiro sem passo manual."""
    token = await _empresa(api)
    produto = await api.post(
        "/catalogo/produtos",
        json={"nome": "Espetinho", "preco": "12.00", "estoque_atual": "10"},
        headers=_auth(token),
    )
    await api.post(
        "/vendas/",
        json={
            "itens": [{"produto_id": produto.json()["id"], "quantidade": "3"}],
            "pagamentos": [{"forma": "PIX", "valor": "36.00"}],
        },
        headers=_auth(token),
    )

    from datetime import datetime, timezone

    hoje = datetime.now(timezone.utc).date().isoformat()
    r = await api.get(
        "/financeiro/resumo", params={"inicio": hoje, "fim": hoje}, headers=_auth(token)
    )
    dados = r.json()
    assert float(dados["receitas"]) == 36.0
    assert dados["por_categoria"][0]["categoria_nome"] == "Vendas"


async def test_recorrencia_de_uma_empresa_nao_vaza_na_outra(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")
    await _aluguel(api, token_a)

    r = await api.post(
        "/financeiro/recorrencias/materializar",
        params={"ate": "2026-06-06"},
        headers=_auth(token_b),
    )
    assert r.json()["geradas"] == 0
    assert (await api.get("/financeiro/lancamentos", headers=_auth(token_b))).json() == []


async def test_job_processa_todas_as_empresas_com_o_modulo_ligado(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")
    await _aluguel(api, token_a)
    await _aluguel(api, token_b)

    # A empresa B cancela o módulo financeiro: o job deve ignorá-la.
    await api.put("/whitelabel/modulos/financeiro", json={"ativo": False}, headers=_auth(token_b))

    from datetime import date

    from app.core.db import get_prisma
    from app.modules.financeiro.job import rodar

    resultado = await rodar(get_prisma(), date(2026, 2, 6))
    assert resultado.empresas == 1
    assert resultado.geradas == 1
    assert resultado.falhas == []


async def test_modulo_financeiro_desligado_fecha_a_porta(api):
    token = await _empresa(api)
    await api.put("/whitelabel/modulos/financeiro", json={"ativo": False}, headers=_auth(token))
    r = await api.get("/financeiro/lancamentos", headers=_auth(token))
    assert r.status_code == 403


async def test_categoria_em_uso_nao_sai(api):
    token = await _empresa(api)
    cat = await api.post(
        "/financeiro/categorias", json={"nome": "Insumos", "tipo": "DESPESA"}, headers=_auth(token)
    )
    await api.post(
        "/financeiro/lancamentos",
        json={
            "descricao": "Carvão",
            "valor": "80.00",
            "tipo": "DESPESA",
            "data": "2026-01-09",
            "categoria_id": cat.json()["id"],
        },
        headers=_auth(token),
    )
    r = await api.delete(f"/financeiro/categorias/{cat.json()['id']}", headers=_auth(token))
    assert r.status_code == 409


# --------------------------------------------------------- painel de devedores --
async def test_devedores_pela_api_isola_por_tenant(api):
    """O que só o banco prova aqui: a busca em duas idas (pedido, depois cliente) não
    vaza nada de outro tenant — cada `find_many` já passa pelo `TenantDB`."""
    a = await _empresa(api, "dono@a.com", "Empresa A")
    b = await _empresa(api, "dono@b.com", "Empresa B")

    async def _vender_fiado(token, nome_cliente, preco):
        produto = await api.post(
            "/catalogo/produtos",
            json={"nome": "Item", "preco": preco, "estoque_atual": "10"},
            headers=_auth(token),
        )
        cliente = await api.post(
            "/catalogo/clientes", json={"nome": nome_cliente}, headers=_auth(token)
        )
        venda = await api.post(
            "/vendas/",
            json={
                "cliente_id": cliente.json()["id"],
                "itens": [{"produto_id": produto.json()["id"], "quantidade": "1"}],
                "pagamentos": [{"forma": "FIADO", "valor": preco}],
            },
            headers=_auth(token),
        )
        assert venda.status_code == 201, venda.text

    await _vender_fiado(a, "Cliente da A", "12.00")
    await _vender_fiado(b, "Cliente da B", "50.00")

    devedores_a = (await api.get("/financeiro/devedores", headers=_auth(a))).json()
    assert [d["cliente_nome"] for d in devedores_a] == ["Cliente da A"]

    devedores_b = (await api.get("/financeiro/devedores", headers=_auth(b))).json()
    assert [d["cliente_nome"] for d in devedores_b] == ["Cliente da B"]
