"""Troca de senha e o gate de senha provisória, pela API contra Postgres real.

Fecha o buraco do onboarding: o fornecedor entrega uma senha provisória
(`app.modules.plataforma.service.criar_cliente`), e até aqui não existia caminho
nenhum, nem na API nem na tela, para o cliente trocá-la.
"""
import pytest

pytestmark = pytest.mark.integracao


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _registrar(api, email: str, empresa: str) -> dict:
    r = await api.post(
        "/auth/registro",
        json={"nome": "Fulano", "email": email, "senha": "senha-de-teste", "nome_empresa": empresa},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_registro_normal_nao_exige_trocar_senha(api):
    dados = await _registrar(api, "dono@a.com", "Empresa A")
    me = await api.get("/auth/me", headers=_auth(dados["access_token"]))
    assert me.status_code == 200
    assert me.json()["senha_provisoria"] is False


async def test_conta_do_onboarding_do_fornecedor_exige_trocar_senha(api):
    admin_token = (await _registrar(api, "eu@gestaomais.com", "Minha Software House"))[
        "access_token"
    ]
    from app.core.db import get_prisma

    await get_prisma().usuario.update(
        where={"email": "eu@gestaomais.com"}, data={"plataformaAdmin": True}
    )
    login_admin = await api.post(
        "/auth/login", json={"email": "eu@gestaomais.com", "senha": "senha-de-teste"}
    )
    admin_token = login_admin.json()["access_token"]

    criada = await api.post(
        "/plataforma/empresas",
        json={
            "nome_empresa": "Espetaria do Zé",
            "nome_responsavel": "José",
            "email_responsavel": "ze@espetaria.com",
            "senha_provisoria": "senha-do-onboarding",
        },
        headers=_auth(admin_token),
    )
    assert criada.status_code == 201, criada.text

    login_cliente = await api.post(
        "/auth/login", json={"email": "ze@espetaria.com", "senha": "senha-do-onboarding"}
    )
    token_cliente = login_cliente.json()["access_token"]

    me = await api.get("/auth/me", headers=_auth(token_cliente))
    assert me.json()["senha_provisoria"] is True


async def test_trocar_senha_com_sucesso(api):
    dados = await _registrar(api, "dono@a.com", "Empresa A")
    token = dados["access_token"]

    r = await api.put(
        "/auth/senha",
        json={"senha_atual": "senha-de-teste", "senha_nova": "senha-bem-nova"},
        headers=_auth(token),
    )
    assert r.status_code == 204

    # A senha antiga não abre mais.
    velha = await api.post(
        "/auth/login", json={"email": "dono@a.com", "senha": "senha-de-teste"}
    )
    assert velha.status_code == 401

    # A nova abre.
    nova = await api.post(
        "/auth/login", json={"email": "dono@a.com", "senha": "senha-bem-nova"}
    )
    assert nova.status_code == 200


async def test_trocar_senha_com_senha_atual_errada(api):
    dados = await _registrar(api, "dono@a.com", "Empresa A")
    r = await api.put(
        "/auth/senha",
        json={"senha_atual": "chute-errado", "senha_nova": "senha-bem-nova"},
        headers=_auth(dados["access_token"]),
    )
    assert r.status_code == 401


async def test_trocar_senha_sem_token_e_recusado(api):
    r = await api.put(
        "/auth/senha", json={"senha_atual": "x", "senha_nova": "senha-bem-nova"}
    )
    assert r.status_code == 401


async def test_trocar_senha_curta_e_recusada_pela_validacao(api):
    dados = await _registrar(api, "dono@a.com", "Empresa A")
    r = await api.put(
        "/auth/senha",
        json={"senha_atual": "senha-de-teste", "senha_nova": "curta"},
        headers=_auth(dados["access_token"]),
    )
    assert r.status_code == 422


async def test_uma_conta_nao_troca_a_senha_da_outra(api):
    """O token identifica de quem é a troca — não existe parâmetro de usuário na rota."""
    a = await _registrar(api, "a@x.com", "Empresa A")
    await _registrar(api, "b@x.com", "Empresa B")

    await api.put(
        "/auth/senha",
        json={"senha_atual": "senha-de-teste", "senha_nova": "senha-nova-a"},
        headers=_auth(a["access_token"]),
    )

    # A conta B continua com a senha original dela.
    login_b = await api.post(
        "/auth/login", json={"email": "b@x.com", "senha": "senha-de-teste"}
    )
    assert login_b.status_code == 200
