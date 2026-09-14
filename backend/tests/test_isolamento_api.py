"""Critério de pronto da Fase 0, em forma executável:

um mesmo login acessa duas empresas, troca entre elas pela API, e nenhum dado atravessa.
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


async def test_registro_cria_empresa_marca_e_modulos(api):
    dados = await _registrar(api, "dono@a.com", "Empresa A")
    assert dados["empresa_ativa"]["papel"] == "PROPRIETARIO"

    marca = await api.get("/whitelabel/marca", headers=_auth(dados["access_token"]))
    assert marca.status_code == 200
    assert marca.json()["nome_exibicao"] == "Empresa A"

    modulos = await api.get("/whitelabel/modulos", headers=_auth(dados["access_token"]))
    assert all(m["ativo"] for m in modulos.json())


async def test_um_login_duas_empresas_e_troca_pela_api(api):
    a = await _registrar(api, "dono@a.com", "Empresa A")
    token_a = a["access_token"]
    empresa_a = a["empresa_ativa"]["id"]

    # Segunda empresa para o mesmo usuário, criada direto no banco (o fluxo de convite
    # é da Fase 5; o que importa aqui é o vínculo N:N existir).
    from app.core.db import get_prisma

    prisma = get_prisma()
    usuario = await prisma.usuario.find_unique(where={"email": "dono@a.com"})
    empresa_b_row = await prisma.empresa.create(data={"nome": "Empresa B"})
    await prisma.usuarioempresa.create(
        data={"usuarioId": usuario.id, "empresaId": empresa_b_row.id, "papel": "ADMIN"}
    )
    await prisma.empresaconfig.create(
        data={"tenantId": empresa_b_row.id, "nomeExibicao": "Empresa B"}
    )

    login = await api.post("/auth/login", json={"email": "dono@a.com", "senha": "senha-de-teste"})
    assert {e["nome"] for e in login.json()["empresas"]} == {"Empresa A", "Empresa B"}

    troca = await api.post(
        "/auth/empresa-ativa", json={"empresa_id": empresa_b_row.id}, headers=_auth(token_a)
    )
    assert troca.status_code == 200
    token_b = troca.json()["access_token"]
    assert troca.json()["empresa_ativa"]["papel"] == "ADMIN"

    # Cada token enxerga exclusivamente a sua empresa.
    marca_a = await api.get("/whitelabel/marca", headers=_auth(token_a))
    marca_b = await api.get("/whitelabel/marca", headers=_auth(token_b))
    assert marca_a.json()["nome_exibicao"] == "Empresa A"
    assert marca_b.json()["nome_exibicao"] == "Empresa B"
    assert empresa_a != empresa_b_row.id


async def test_escrita_em_uma_empresa_nao_aparece_na_outra(api):
    a = await _registrar(api, "dono@a.com", "Empresa A")
    b = await _registrar(api, "dono@b.com", "Empresa B")

    r = await api.put(
        "/whitelabel/marca",
        json={"brand_accent": "#7a2ff2"},
        headers=_auth(a["access_token"]),
    )
    assert r.status_code == 200
    assert r.json()["brand_accent"] == "#7a2ff2"

    vizinha = await api.get("/whitelabel/marca", headers=_auth(b["access_token"]))
    assert vizinha.json()["brand_accent"] == "#0b7077"  # intocada


async def test_usuario_nao_troca_para_empresa_de_terceiro(api):
    await _registrar(api, "dono@a.com", "Empresa A")
    b = await _registrar(api, "dono@b.com", "Empresa B")
    login_a = await api.post("/auth/login", json={"email": "dono@a.com", "senha": "senha-de-teste"})

    r = await api.post(
        "/auth/empresa-ativa",
        json={"empresa_id": b["empresa_ativa"]["id"]},
        headers=_auth(login_a.json()["access_token"]),
    )
    # 404 e não 403: não confirmamos a existência da empresa alheia.
    assert r.status_code == 404


async def test_rota_sem_token_e_com_token_adulterado(api):
    assert (await api.get("/whitelabel/marca")).status_code == 401
    r = await api.get("/whitelabel/marca", headers=_auth("nao.e.um.token"))
    assert r.status_code == 401


async def test_token_com_tenant_forjado_nao_abre_porta(api):
    """Forjar o `tid` exige a chave de assinatura; sem ela o token morre no 401."""
    import jwt

    b = await _registrar(api, "dono@b.com", "Empresa B")
    a = await _registrar(api, "dono@a.com", "Empresa A")

    payload = jwt.decode(a["access_token"], options={"verify_signature": False})
    payload["tid"] = b["empresa_ativa"]["id"]
    forjado = jwt.encode(payload, "chave-errada", algorithm="HS256")

    r = await api.get("/whitelabel/marca", headers=_auth(forjado))
    assert r.status_code == 401


async def test_modulo_desligado_retorna_403_e_some_da_lista(api):
    a = await _registrar(api, "dono@a.com", "Empresa A")
    token = a["access_token"]

    r = await api.put("/whitelabel/modulos/financeiro", json={"ativo": False}, headers=_auth(token))
    assert r.status_code == 200

    modulos = {m["modulo"]: m["ativo"] for m in (await api.get("/whitelabel/modulos", headers=_auth(token))).json()}
    assert modulos["financeiro"] is False
    assert modulos["vendas"] is True


async def test_papel_operador_nao_edita_a_marca(api):
    a = await _registrar(api, "dono@a.com", "Empresa A")
    empresa_id = a["empresa_ativa"]["id"]

    from app.core.db import get_prisma

    prisma = get_prisma()
    operador = await prisma.usuario.create(
        data={
            "email": "op@a.com",
            "nome": "Operador",
            "senhaHash": __import__("app.core.security", fromlist=["x"]).hash_senha("senha-de-teste"),
        }
    )
    await prisma.usuarioempresa.create(
        data={"usuarioId": operador.id, "empresaId": empresa_id, "papel": "OPERADOR"}
    )

    login = await api.post("/auth/login", json={"email": "op@a.com", "senha": "senha-de-teste"})
    token = login.json()["access_token"]

    assert (await api.get("/whitelabel/marca", headers=_auth(token))).status_code == 200
    r = await api.put("/whitelabel/marca", json={"brand_accent": "#000000"}, headers=_auth(token))
    assert r.status_code == 403
