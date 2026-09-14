"""Documentos pela API, contra Postgres real.

O percurso do critério de pronto, em toques: emitir, assinar, compartilhar.
"""
import pytest

pytestmark = pytest.mark.integracao


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _empresa(api, email="dono@a.com", nome="Empresa A", verificar=True) -> str:
    r = await api.post(
        "/auth/registro",
        json={"nome": "Dono", "email": email, "senha": "senha-de-teste", "nome_empresa": nome},
    )
    assert r.status_code == 201, r.text
    if verificar:
        # Assinar exige conta verificada; o fluxo de verificação é da Fase 5.
        from app.core.db import get_prisma

        await get_prisma().usuario.update(
            where={"email": email}, data={"verificado": True}
        )
    return r.json()["access_token"]


async def _orcamento(api, token, cliente_id=None):
    r = await api.post(
        "/documentos/",
        json={
            "tipo": "ORCAMENTO",
            "titulo": "Festa de aniversário",
            "cliente_id": cliente_id,
            "itens": [
                {"nome": "Espetinho", "quantidade": "50", "preco_unitario": "12.00"},
                {"nome": "Taxa de serviço", "quantidade": "1", "preco_unitario": "150.00"},
            ],
            "desconto": "50.00",
            "valido_ate": "2026-04-30",
        },
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_orcamento_sai_assinado_com_a_marca_e_pronto_para_enviar(api):
    """Os três toques: emitir, assinar, compartilhar."""
    token = await _empresa(api)
    await api.put(
        "/whitelabel/marca",
        json={"brand_accent": "#b4372c", "nome_exibicao": "Espetaria do Zé"},
        headers=_auth(token),
    )
    cliente = await api.post(
        "/catalogo/clientes",
        json={"nome": "Maria Souza", "telefone": "(11) 98888-7777"},
        headers=_auth(token),
    )

    # 1 — emitir
    doc = await _orcamento(api, token, cliente.json()["id"])
    assert doc["conteudo"]["total"] == "700.00"

    # 2 — assinar
    assinado = await api.post(f"/documentos/{doc['id']}/assinar", headers=_auth(token))
    assert assinado.status_code == 200
    assert assinado.json()["assinatura"]["assinado"] is True

    # 3 — compartilhar
    share = await api.get(f"/documentos/{doc['id']}/compartilhar", headers=_auth(token))
    assert share.json()["url_whatsapp"].startswith("https://wa.me/5511988887777?text=")

    # e o documento sai com a marca da empresa
    html = await api.get(f"/documentos/{doc['id']}/html", headers=_auth(token))
    assert "#b4372c" in html.text
    assert "Espetaria do Zé" in html.text
    assert "CONTA VERIFICADA" in html.text


async def test_dois_pdfs_de_empresas_diferentes_saem_com_marcas_diferentes(api):
    """O teste que o plano nomeia, pela API."""
    token_a = await _empresa(api, "dono@a.com", "Espetaria do Zé")
    token_b = await _empresa(api, "dono@b.com", "Oficina Central")
    await api.put("/whitelabel/marca", json={"brand_accent": "#b4372c"}, headers=_auth(token_a))
    await api.put("/whitelabel/marca", json={"brand_accent": "#0b7077"}, headers=_auth(token_b))

    doc_a = await _orcamento(api, token_a)
    doc_b = await _orcamento(api, token_b)

    html_a = (await api.get(f"/documentos/{doc_a['id']}/html", headers=_auth(token_a))).text
    html_b = (await api.get(f"/documentos/{doc_b['id']}/html", headers=_auth(token_b))).text

    assert "#b4372c" in html_a and "#b4372c" not in html_b
    assert "#0b7077" in html_b and "#0b7077" not in html_a
    assert "Espetaria do Zé" in html_a
    assert "Oficina Central" in html_b


async def test_verificacao_acusa_adulteracao_no_banco(api):
    token = await _empresa(api)
    doc = await _orcamento(api, token)
    await api.post(f"/documentos/{doc['id']}/assinar", headers=_auth(token))

    assert (await api.get(f"/documentos/{doc['id']}/verificar", headers=_auth(token))).json()[
        "valida"
    ] is True

    from app.core.db import get_prisma

    # Alteração direta no banco, por fora da API.
    await get_prisma().execute_raw(
        """UPDATE documento SET titulo = 'Adulterado' WHERE id = $1""", doc["id"]
    )

    resultado = (
        await api.get(f"/documentos/{doc['id']}/verificar", headers=_auth(token))
    ).json()
    assert resultado["valida"] is False
    assert "alterado" in resultado["motivo"]


async def test_conta_nao_verificada_nao_assina(api):
    token = await _empresa(api, verificar=False)
    doc = await _orcamento(api, token)
    r = await api.post(f"/documentos/{doc['id']}/assinar", headers=_auth(token))
    assert r.status_code == 403


async def test_recibo_a_partir_de_uma_venda(api):
    token = await _empresa(api)
    cliente = await api.post(
        "/catalogo/clientes", json={"nome": "Maria"}, headers=_auth(token)
    )
    produto = await api.post(
        "/catalogo/produtos",
        json={"nome": "Espetinho", "preco": "12.00", "estoque_atual": "10"},
        headers=_auth(token),
    )
    pedido = await api.post(
        "/vendas/",
        json={
            "cliente_id": cliente.json()["id"],
            "itens": [{"produto_id": produto.json()["id"], "quantidade": "3"}],
            "pagamentos": [{"forma": "PIX", "valor": "36.00"}],
        },
        headers=_auth(token),
    )

    r = await api.post(
        f"/documentos/de-pedido/{pedido.json()['id']}", json={}, headers=_auth(token)
    )
    assert r.status_code == 201, r.text
    assert r.json()["conteudo"]["total"] == "36.00"
    assert r.json()["tipo"] == "RECIBO"


async def test_documento_de_outra_empresa_da_404(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")
    doc = await _orcamento(api, token_a)

    assert (await api.get(f"/documentos/{doc['id']}", headers=_auth(token_b))).status_code == 404
    assert (
        await api.get(f"/documentos/{doc['id']}/html", headers=_auth(token_b))
    ).status_code == 404


async def test_numeracao_por_tipo_e_por_empresa(api):
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")

    assert (await _orcamento(api, token_a))["numero"] == 1
    assert (await _orcamento(api, token_a))["numero"] == 2
    assert (await _orcamento(api, token_b))["numero"] == 1

    recibo = await api.post(
        "/documentos/",
        json={
            "tipo": "RECIBO",
            "titulo": "Serviço",
            "itens": [{"nome": "Conserto", "quantidade": "1", "preco_unitario": "200.00"}],
        },
        headers=_auth(token_a),
    )
    assert recibo.json()["numero"] == 1  # recibo tem a própria sequência


async def test_modulo_documentos_desligado_fecha_a_porta(api):
    token = await _empresa(api)
    await api.put("/whitelabel/modulos/documentos", json={"ativo": False}, headers=_auth(token))
    assert (await api.get("/documentos/", headers=_auth(token))).status_code == 403
