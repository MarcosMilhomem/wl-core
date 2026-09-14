"""Critério de pronto da Fase 4, metade do backend.

O plano pede: "duas empresas, dois temas, um módulo ligado só em uma". A outra metade —
o módulo sumindo da navegação — está em web/lib/__tests__/navegacao.test.ts, que roda
sem banco.
"""
import pytest

pytestmark = pytest.mark.integracao


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _empresa(api, email: str, nome: str) -> str:
    r = await api.post(
        "/auth/registro",
        json={"nome": "Dono", "email": email, "senha": "senha-de-teste", "nome_empresa": nome},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


async def test_duas_empresas_dois_temas_um_modulo_ligado_so_em_uma(api):
    token_a = await _empresa(api, "dono@a.com", "Espetaria do Zé")
    token_b = await _empresa(api, "dono@b.com", "Oficina Central")

    # -- dois temas ------------------------------------------------------------
    await api.put(
        "/whitelabel/marca",
        json={
            "brand_accent": "#b4372c",
            "brand_accent_soft": "#fbeae8",
            "logo_url": "https://exemplo.test/espetaria.png",
        },
        headers=_auth(token_a),
    )
    await api.put(
        "/whitelabel/marca",
        json={"brand_accent": "#0b7077", "brand_accent_soft": "#e3f0f0"},
        headers=_auth(token_b),
    )

    marca_a = (await api.get("/whitelabel/marca", headers=_auth(token_a))).json()
    marca_b = (await api.get("/whitelabel/marca", headers=_auth(token_b))).json()

    assert marca_a["brand_accent"] == "#b4372c"
    assert marca_b["brand_accent"] == "#0b7077"
    assert marca_a["nome_exibicao"] == "Espetaria do Zé"
    assert marca_b["nome_exibicao"] == "Oficina Central"
    assert marca_a["logo_url"] == "https://exemplo.test/espetaria.png"
    assert marca_b["logo_url"] is None  # cai nas iniciais, sem quebrar

    # -- um módulo ligado só em uma --------------------------------------------
    await api.put("/whitelabel/modulos/financeiro", json={"ativo": False}, headers=_auth(token_b))

    modulos_a = {m["modulo"]: m["ativo"] for m in (await api.get("/whitelabel/modulos", headers=_auth(token_a))).json()}
    modulos_b = {m["modulo"]: m["ativo"] for m in (await api.get("/whitelabel/modulos", headers=_auth(token_b))).json()}
    assert modulos_a["financeiro"] is True
    assert modulos_b["financeiro"] is False

    # A empresa A usa; a B leva 403 na mesma rota, com o mesmo código.
    assert (await api.get("/financeiro/lancamentos", headers=_auth(token_a))).status_code == 200
    recusa = await api.get("/financeiro/lancamentos", headers=_auth(token_b))
    assert recusa.status_code == 403
    assert "não contratado" in recusa.json()["detail"]

    # E desligar um módulo não derruba os vizinhos.
    assert (await api.get("/catalogo/produtos", headers=_auth(token_b))).status_code == 200
    assert (await api.get("/documentos/", headers=_auth(token_b))).status_code == 200


async def test_trocar_a_cor_nao_exige_deploy_nem_toca_no_vizinho(api):
    """Mudar a marca é uma linha de banco; a próxima leitura já vem diferente."""
    token_a = await _empresa(api, "dono@a.com", "Empresa A")
    token_b = await _empresa(api, "dono@b.com", "Empresa B")

    antes = (await api.get("/whitelabel/marca", headers=_auth(token_a))).json()
    assert antes["brand_accent"] == "#0b7077"  # padrão do cadastro

    await api.put("/whitelabel/marca", json={"brand_accent": "#7a2ff2"}, headers=_auth(token_a))

    depois = (await api.get("/whitelabel/marca", headers=_auth(token_a))).json()
    vizinha = (await api.get("/whitelabel/marca", headers=_auth(token_b))).json()
    assert depois["brand_accent"] == "#7a2ff2"
    assert vizinha["brand_accent"] == "#0b7077"


async def test_cor_invalida_e_recusada_antes_de_chegar_ao_banco(api):
    """Um valor livre viraria injeção de CSS na raiz do documento."""
    token = await _empresa(api, "dono@a.com", "Empresa A")
    r = await api.put(
        "/whitelabel/marca",
        json={"brand_accent": "red; background: url(https://mau.test/x)"},
        headers=_auth(token),
    )
    assert r.status_code == 422

    marca = (await api.get("/whitelabel/marca", headers=_auth(token))).json()
    assert marca["brand_accent"] == "#0b7077"


async def test_religar_o_modulo_devolve_o_acesso(api):
    token = await _empresa(api, "dono@a.com", "Empresa A")

    await api.put("/whitelabel/modulos/financeiro", json={"ativo": False}, headers=_auth(token))
    assert (await api.get("/financeiro/lancamentos", headers=_auth(token))).status_code == 403

    await api.put("/whitelabel/modulos/financeiro", json={"ativo": True}, headers=_auth(token))
    assert (await api.get("/financeiro/lancamentos", headers=_auth(token))).status_code == 200


async def test_modulo_inexistente_nao_pode_ser_ligado(api):
    """A fronteira da base é fechada: módulo fora da lista é orçamento, não flag."""
    token = await _empresa(api, "dono@a.com", "Empresa A")
    r = await api.put("/whitelabel/modulos/erp", json={"ativo": True}, headers=_auth(token))
    assert r.status_code == 404
