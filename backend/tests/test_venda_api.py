"""Critério de pronto da Fase 1 pela interface real:

fechar uma venda completa e ver o estoque baixar e o lançamento aparecer no financeiro,
sem passo manual. Aqui contra Postgres de verdade — transação real, constraint real.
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


async def _produto(api, token, nome="Espetinho", preco="12.00", estoque="10", codigo=None):
    r = await api.post(
        "/catalogo/produtos",
        json={
            "nome": nome,
            "preco": preco,
            "estoque_atual": estoque,
            "codigo_barras": codigo,
        },
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_venda_completa_baixa_estoque_e_lanca_no_financeiro(api):
    token = await _empresa(api)
    produto = await _produto(api, token, codigo="7891000100103")

    r = await api.post(
        "/vendas/",
        json={
            "itens": [{"produto_id": produto["id"], "quantidade": "3"}],
            "pagamentos": [{"forma": "PIX", "valor": "36.00"}],
        },
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    pedido = r.json()
    assert pedido["numero"] == 1
    assert pedido["status"] == "ABERTO"

    depois = await api.get(f"/catalogo/produtos/{produto['id']}", headers=_auth(token))
    assert float(depois.json()["estoque_atual"]) == 7.0

    from app.core.db import get_prisma

    lancamentos = await get_prisma().lancamentofinanceiro.find_many()
    assert len(lancamentos) == 1
    assert float(lancamentos[0].valor) == 36.0
    assert lancamentos[0].pago is True


async def test_rollback_real_do_postgres_quando_falta_estoque_no_segundo_item(api):
    token = await _empresa(api)
    ok = await _produto(api, token, nome="Refrigerante", preco="6.00", estoque="50")
    faltando = await _produto(api, token, nome="Cerveja", preco="9.00", estoque="1")

    r = await api.post(
        "/vendas/",
        json={
            "itens": [
                {"produto_id": ok["id"], "quantidade": "2"},
                {"produto_id": faltando["id"], "quantidade": "5"},
            ],
            "pagamentos": [{"forma": "DINHEIRO", "valor": "57.00"}],
        },
        headers=_auth(token),
    )
    assert r.status_code == 409

    # O banco desfez tudo: o estoque do primeiro item não ficou baixado.
    depois = await api.get(f"/catalogo/produtos/{ok['id']}", headers=_auth(token))
    assert float(depois.json()["estoque_atual"]) == 50.0

    from app.core.db import get_prisma

    assert await get_prisma().pedido.count() == 0
    assert await get_prisma().lancamentofinanceiro.count() == 0


async def test_busca_por_codigo_de_barras_do_leitor(api):
    token = await _empresa(api)
    produto = await _produto(api, token, codigo="7891000100103")

    r = await api.get(
        "/catalogo/produtos", params={"codigo_barras": "7891000100103"}, headers=_auth(token)
    )
    assert [p["id"] for p in r.json()] == [produto["id"]]


async def test_venda_fiado_fica_como_receita_a_receber(api):
    token = await _empresa(api)
    produto = await _produto(api, token)
    cliente = await api.post("/catalogo/clientes", json={"nome": "Maria"}, headers=_auth(token))

    r = await api.post(
        "/vendas/",
        json={
            "cliente_id": cliente.json()["id"],
            "itens": [{"produto_id": produto["id"], "quantidade": "2"}],
            "pagamentos": [{"forma": "FIADO", "valor": "24.00"}],
        },
        headers=_auth(token),
    )
    assert r.status_code == 201

    from app.core.db import get_prisma

    lancamento = (await get_prisma().lancamentofinanceiro.find_many())[0]
    assert lancamento.pago is False


async def test_produto_de_outra_empresa_nao_entra_na_venda(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")
    produto_a = await _produto(api, token_a)

    r = await api.post(
        "/vendas/",
        json={
            "itens": [{"produto_id": produto_a["id"], "quantidade": "1"}],
            "pagamentos": [{"forma": "PIX", "valor": "12.00"}],
        },
        headers=_auth(token_b),
    )
    assert r.status_code == 404


async def test_numero_do_pedido_reinicia_em_cada_empresa(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")

    async def vender(token):
        produto = await _produto(api, token)
        r = await api.post(
            "/vendas/",
            json={
                "itens": [{"produto_id": produto["id"], "quantidade": "1"}],
                "pagamentos": [{"forma": "PIX", "valor": "12.00"}],
            },
            headers=_auth(token),
        )
        return r.json()["numero"]

    assert await vender(token_a) == 1
    assert await vender(token_b) == 1
    assert await vender(token_a) == 2


async def test_kanban_e_cancelamento_pela_api(api):
    token = await _empresa(api)
    produto = await _produto(api, token)
    r = await api.post(
        "/vendas/",
        json={
            "itens": [{"produto_id": produto["id"], "quantidade": "4"}],
            "pagamentos": [{"forma": "PIX", "valor": "48.00"}],
        },
        headers=_auth(token),
    )
    pedido_id = r.json()["id"]

    quadro = await api.get("/vendas/kanban", headers=_auth(token))
    assert [p["id"] for p in quadro.json()["ABERTO"]] == [pedido_id]

    mover = await api.put(
        f"/vendas/{pedido_id}/status", json={"status": "EM_PREPARO"}, headers=_auth(token)
    )
    assert mover.status_code == 200

    cancelar = await api.put(
        f"/vendas/{pedido_id}/status", json={"status": "CANCELADO"}, headers=_auth(token)
    )
    assert cancelar.status_code == 200

    # Cancelar devolveu o estoque e desfez o lançamento.
    depois = await api.get(f"/catalogo/produtos/{produto['id']}", headers=_auth(token))
    assert float(depois.json()["estoque_atual"]) == 10.0

    from app.core.db import get_prisma

    assert await get_prisma().lancamentofinanceiro.count() == 0


async def test_modulo_vendas_desligado_fecha_a_porta(api):
    token = await _empresa(api)
    r = await api.put("/whitelabel/modulos/vendas", json={"ativo": False}, headers=_auth(token))
    assert r.status_code == 200

    venda = await api.post(
        "/vendas/",
        json={
            "itens": [{"produto_id": "qualquer", "quantidade": "1"}],
            "pagamentos": [{"forma": "PIX", "valor": "1.00"}],
        },
        headers=_auth(token),
    )
    assert venda.status_code == 403
    # Catálogo segue ligado: desligar um módulo não derruba o vizinho.
    assert (await api.get("/catalogo/produtos", headers=_auth(token))).status_code == 200


async def test_codigo_de_barras_repetido_barra_na_constraint_do_banco(api):
    token = await _empresa(api)
    await _produto(api, token, codigo="7891000100103")
    r = await api.post(
        "/catalogo/produtos",
        json={"nome": "Clone", "preco": "1.00", "codigo_barras": "7891000100103"},
        headers=_auth(token),
    )
    assert r.status_code == 409
