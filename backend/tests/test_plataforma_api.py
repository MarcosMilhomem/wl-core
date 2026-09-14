"""Plataforma pela API, contra Postgres real.

O foco aqui é autorização: quem abre o painel do fornecedor e quem não abre.
As regras de negócio estão em test_plataforma.py.
"""
import pytest

pytestmark = pytest.mark.integracao


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _conta(api, email: str, empresa: str) -> str:
    r = await api.post(
        "/auth/registro",
        json={"nome": "Fulano", "email": email, "senha": "senha-de-teste", "nome_empresa": empresa},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


async def _promover_a_admin(email: str) -> None:
    """A flag só é concedida no banco — não existe rota que promova ninguém (ADR 0014)."""
    from app.core.db import get_prisma

    await get_prisma().usuario.update(where={"email": email}, data={"plataformaAdmin": True})


async def _admin(api, email="eu@gestaomais.com") -> str:
    await _conta(api, email, "Minha Software House")
    await _promover_a_admin(email)
    # Precisa entrar de novo: o token antigo não carrega o claim `plat`.
    r = await api.post("/auth/login", json={"email": email, "senha": "senha-de-teste"})
    assert r.json()["plataforma_admin"] is True
    return r.json()["access_token"]


# ------------------------------------------------------------- autorização ----
async def test_cliente_comum_nao_enxerga_o_painel_do_fornecedor(api):
    token = await _conta(api, "dono@espetaria.com", "Espetaria")

    for caminho in ("/plataforma/panorama", "/plataforma/empresas", "/plataforma/cobrancas"):
        r = await api.get(caminho, headers=_auth(token))
        # 404 e não 403: a existência do painel não se confirma para quem não o administra.
        assert r.status_code == 404, caminho


async def test_proprietario_de_empresa_tambem_nao_entra(api):
    """Ser dono da própria empresa é poder dentro dela, não sobre a plataforma."""
    token = await _conta(api, "dono@espetaria.com", "Espetaria")
    login = await api.post(
        "/auth/login", json={"email": "dono@espetaria.com", "senha": "senha-de-teste"}
    )
    assert login.json()["empresa_ativa"]["papel"] == "PROPRIETARIO"
    assert login.json()["plataforma_admin"] is False

    assert (await api.get("/plataforma/empresas", headers=_auth(token))).status_code == 404


async def test_admin_de_plataforma_entra(api):
    token = await _admin(api)
    r = await api.get("/plataforma/panorama", headers=_auth(token))
    assert r.status_code == 200
    assert r.json()["empresas"] >= 1


async def test_token_antigo_sem_o_claim_nao_serve(api):
    """A flag no banco não basta: o token precisa ter sido emitido depois dela."""
    token_antigo = await _conta(api, "eu@gestaomais.com", "Minha Software House")
    await _promover_a_admin("eu@gestaomais.com")

    assert (await api.get("/plataforma/empresas", headers=_auth(token_antigo))).status_code == 404

    novo = await api.post(
        "/auth/login", json={"email": "eu@gestaomais.com", "senha": "senha-de-teste"}
    )
    assert (
        await api.get("/plataforma/empresas", headers=_auth(novo.json()["access_token"]))
    ).status_code == 200


async def test_revogar_a_flag_fecha_a_porta_sem_esperar_o_token_expirar(api):
    token = await _admin(api)
    assert (await api.get("/plataforma/empresas", headers=_auth(token))).status_code == 200

    from app.core.db import get_prisma

    await get_prisma().usuario.update(
        where={"email": "eu@gestaomais.com"}, data={"plataformaAdmin": False}
    )

    # O token continua válido e ainda diz `plat: true`, mas o banco manda.
    assert (await api.get("/plataforma/empresas", headers=_auth(token))).status_code == 404


async def test_nao_existe_rota_que_promova_alguem_a_admin(api):
    """Escalada de privilégio por API seria o pior buraco deste desenho."""
    token = await _admin(api)
    rotas = (await api.get("/openapi.json")).json()["paths"]
    suspeitas = [
        caminho
        for caminho in rotas
        if "plataforma-admin" in caminho or "promover" in caminho or "superadmin" in caminho
    ]
    assert suspeitas == []
    del token


# ------------------------------------------------- onboarding ponta a ponta ----
async def test_do_zero_ao_primeiro_acesso_do_cliente(api):
    """Critério de pronto da Fase 5: cliente novo pronto para usar, sem tocar em código."""
    token = await _admin(api)

    plano = await api.post(
        "/plataforma/planos",
        json={
            "nome": "Base",
            "mensalidade": "150.00",
            "setup": "3000.00",
            "modulos": ["catalogo", "vendas", "financeiro", "documentos"],
        },
        headers=_auth(token),
    )
    assert plano.status_code == 201, plano.text

    criada = await api.post(
        "/plataforma/empresas",
        json={
            "nome_empresa": "Espetaria do Zé",
            "nome_responsavel": "José da Silva",
            "email_responsavel": "ze@espetaria.com",
            "senha_provisoria": "primeiro-acesso",
            "brand_accent": "#b4372c",
            "plano_id": plano.json()["id"],
            "situacao": "ATIVA",
        },
        headers=_auth(token),
    )
    assert criada.status_code == 201, criada.text

    # O cliente entra com o que foi entregue a ele e já encontra a marca dele.
    login = await api.post(
        "/auth/login", json={"email": "ze@espetaria.com", "senha": "primeiro-acesso"}
    )
    assert login.status_code == 200
    token_cliente = login.json()["access_token"]
    assert login.json()["plataforma_admin"] is False

    marca = await api.get("/whitelabel/marca", headers=_auth(token_cliente))
    assert marca.json()["brand_accent"] == "#b4372c"
    assert marca.json()["nome_exibicao"] == "Espetaria do Zé"

    # E os módulos contratados respondem.
    assert (await api.get("/catalogo/produtos", headers=_auth(token_cliente))).status_code == 200
    assert (
        await api.get("/financeiro/lancamentos", headers=_auth(token_cliente))
    ).status_code == 200


async def test_modulo_desligado_pelo_fornecedor_fecha_a_api_do_cliente(api):
    token = await _admin(api)
    criada = await api.post(
        "/plataforma/empresas",
        json={
            "nome_empresa": "Oficina",
            "nome_responsavel": "Ana",
            "email_responsavel": "ana@oficina.com",
            "senha_provisoria": "primeiro-acesso",
            "modulos": ["catalogo", "vendas", "financeiro", "documentos"],
        },
        headers=_auth(token),
    )
    empresa_id = criada.json()["empresa_id"]
    login = await api.post(
        "/auth/login", json={"email": "ana@oficina.com", "senha": "primeiro-acesso"}
    )
    token_cliente = login.json()["access_token"]
    assert (
        await api.get("/financeiro/lancamentos", headers=_auth(token_cliente))
    ).status_code == 200

    r = await api.put(
        f"/plataforma/empresas/{empresa_id}/modulos/financeiro",
        json={"ativo": False},
        headers=_auth(token),
    )
    assert r.status_code == 200

    assert (
        await api.get("/financeiro/lancamentos", headers=_auth(token_cliente))
    ).status_code == 403


async def test_cobranca_gerada_e_baixada_pela_api(api):
    token = await _admin(api)
    plano = await api.post(
        "/plataforma/planos",
        json={"nome": "Base", "mensalidade": "150.00", "modulos": ["catalogo"]},
        headers=_auth(token),
    )
    await api.post(
        "/plataforma/empresas",
        json={
            "nome_empresa": "Espetaria",
            "nome_responsavel": "Ze",
            "email_responsavel": "ze@x.com",
            "senha_provisoria": "primeiro-acesso",
            "plano_id": plano.json()["id"],
            "situacao": "ATIVA",
        },
        headers=_auth(token),
    )

    gerar = await api.post(
        "/plataforma/cobrancas/gerar", params={"competencia": "2026-03"}, headers=_auth(token)
    )
    assert gerar.json()["geradas"] == 1

    de_novo = await api.post(
        "/plataforma/cobrancas/gerar", params={"competencia": "2026-03"}, headers=_auth(token)
    )
    assert de_novo.json()["geradas"] == 0  # unique do banco garante

    cobranca = (await api.get("/plataforma/cobrancas", headers=_auth(token))).json()[0]
    baixa = await api.post(
        f"/plataforma/cobrancas/{cobranca['id']}/baixar", headers=_auth(token)
    )
    assert baixa.json()["status"] == "PAGA"


async def test_auditoria_registra_quem_fez(api):
    token = await _admin(api)
    criada = await api.post(
        "/plataforma/empresas",
        json={
            "nome_empresa": "Espetaria",
            "nome_responsavel": "Ze",
            "email_responsavel": "ze@x.com",
            "senha_provisoria": "primeiro-acesso",
        },
        headers=_auth(token),
    )
    await api.put(
        f"/plataforma/empresas/{criada.json()['empresa_id']}/situacao",
        json={"situacao": "SUSPENSA", "motivo": "teste de suspensão"},
        headers=_auth(token),
    )

    logs = (await api.get("/plataforma/logs", headers=_auth(token))).json()
    acoes = [l["acao"] for l in logs]
    assert "EMPRESA_CRIADA" in acoes
    assert "EMPRESA_SITUACAO_ALTERADA" in acoes
    assert all(l["autor"] for l in logs)


# ------------------------------------------------------ verificação de conta ----
async def test_fornecedor_verifica_a_conta_e_so_entao_o_cliente_assina(api):
    """O buraco que isto fecha: `Usuario.verificado` nasce `false` e nenhuma rota o
    ligava — assinar documento era funcionalidade inalcançável em produção."""
    admin = await _admin(api)
    dono = await _conta(api, "dono@espetaria.com", "Espetaria do Zé")

    doc = await api.post(
        "/documentos/",
        json={
            "tipo": "RECIBO",
            "titulo": "Serviço prestado",
            "itens": [{"nome": "Bufê", "quantidade": "1", "preco_unitario": "800.00"}],
        },
        headers=_auth(dono),
    )
    assert doc.status_code == 201, doc.text
    doc_id = doc.json()["id"]

    # Antes da verificação: recusa, e a recusa explica o porquê.
    recusa = await api.post(f"/documentos/{doc_id}/assinar", headers=_auth(dono))
    assert recusa.status_code == 403
    assert "verificada" in recusa.json()["detail"]

    empresas = await api.get("/plataforma/empresas", headers=_auth(admin))
    empresa = next(e for e in empresas.json() if e["nome"] == "Espetaria do Zé")
    assert empresa["proprietario_verificado"] is False

    ok = await api.put(
        f"/plataforma/empresas/{empresa['id']}/verificar",
        json={"verificado": True, "motivo": "CNPJ conferido"},
        headers=_auth(admin),
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["proprietario_verificado"] is True

    assinado = await api.post(f"/documentos/{doc_id}/assinar", headers=_auth(dono))
    assert assinado.status_code == 200, assinado.text
    assert assinado.json()["assinatura"]["assinado"] is True

    verificacao = await api.get(f"/documentos/{doc_id}/verificar", headers=_auth(dono))
    assert verificacao.json()["valida"] is True


async def test_verificacao_fica_registrada_no_log_com_o_motivo(api):
    """Verificar identidade é ato do fornecedor: precisa de autor e rastro."""
    admin = await _admin(api)
    await _conta(api, "dono@bar.com", "Bar do Zé")
    empresas = await api.get("/plataforma/empresas", headers=_auth(admin))
    empresa = next(e for e in empresas.json() if e["nome"] == "Bar do Zé")

    await api.put(
        f"/plataforma/empresas/{empresa['id']}/verificar",
        json={"verificado": True, "motivo": "documento apresentado na assinatura do contrato"},
        headers=_auth(admin),
    )
    logs = await api.get("/plataforma/logs", headers=_auth(admin))
    acoes = [linha["acao"] for linha in logs.json()]
    assert "CONTA_VERIFICADA" in acoes


async def test_cliente_nao_verifica_a_propria_conta(api):
    """Uma conta que se autoverifica não confirma nada — a rota é só do fornecedor."""
    dono = await _conta(api, "esperto@empresa.com", "Empresa Esperta")
    r = await api.put(
        "/plataforma/empresas/qualquer-id/verificar",
        json={"verificado": True},
        headers=_auth(dono),
    )
    assert r.status_code == 404
