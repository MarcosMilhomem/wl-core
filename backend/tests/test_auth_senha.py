"""Troca de senha e o estado "provisória" do onboarding.

Fecha o buraco: o onboarding do fornecedor (Fase 5) entrega uma senha provisória, mas
até aqui não existia rota nenhuma para trocá-la — uma "provisória" que nunca é trocada
é uma senha conhecida por terceiros. Ver `app.modules.plataforma.service.criar_cliente`.
"""
import pytest
from fastapi import HTTPException

from app.modules.auth import service as auth
from app.modules.auth.schemas import LoginIn, RegistroIn, TrocaSenhaIn
from tests.fake_prisma import FakePrisma


@pytest.fixture
def prisma() -> FakePrisma:
    return FakePrisma()


async def test_registro_normal_nao_nasce_com_senha_provisoria(prisma):
    """Quem se cadastra sozinho escolheu a própria senha — nada a forçar trocar."""
    dados = await auth.registrar(
        prisma,
        RegistroIn(nome="Zé", email="ze@x.com", senha="senha-de-teste", nome_empresa="Espetaria"),
    )
    me = await auth.obter_me(prisma, dados.empresa_ativa.id and prisma.usuario.linhas[0]["id"])
    assert me.senha_provisoria is False


async def test_conta_entregue_pelo_fornecedor_nasce_provisoria(prisma):
    """Espelha o que `plataforma.service.criar_cliente` grava — sem depender dele."""
    usuario = await prisma.usuario.create(
        data={
            "email": "cliente@x.com",
            "nome": "Cliente",
            "senhaHash": "hash-qualquer",
            "senhaProvisoria": True,
        }
    )
    me = await auth.obter_me(prisma, usuario.id)
    assert me.senha_provisoria is True


async def test_login_nao_muda_o_estado_de_senha_provisoria(prisma):
    await prisma.usuario.create(
        data={
            "email": "cliente@x.com",
            "nome": "Cliente",
            "senhaHash": auth.hash_senha("provisoria123"),
            "senhaProvisoria": True,
        }
    )
    await auth.login(prisma, LoginIn(email="cliente@x.com", senha="provisoria123"))
    usuario = await prisma.usuario.find_unique(where={"email": "cliente@x.com"})
    assert usuario.senhaProvisoria is True  # só a troca de senha muda isso


async def test_trocar_senha_com_sucesso_encerra_o_estado_provisorio(prisma):
    usuario = await prisma.usuario.create(
        data={
            "email": "cliente@x.com",
            "nome": "Cliente",
            "senhaHash": auth.hash_senha("provisoria123"),
            "senhaProvisoria": True,
        }
    )

    await auth.trocar_senha(
        prisma,
        usuario.id,
        TrocaSenhaIn(senha_atual="provisoria123", senha_nova="senha-definitiva"),
    )

    me = await auth.obter_me(prisma, usuario.id)
    assert me.senha_provisoria is False

    # A senha antiga não abre mais; a nova, sim.
    with pytest.raises(HTTPException) as erro:
        await auth.login(prisma, LoginIn(email="cliente@x.com", senha="provisoria123"))
    assert erro.value.status_code == 401

    login = await auth.login(prisma, LoginIn(email="cliente@x.com", senha="senha-definitiva"))
    assert login.access_token


async def test_trocar_senha_com_senha_atual_errada_e_recusado(prisma):
    usuario = await prisma.usuario.create(
        data={
            "email": "cliente@x.com",
            "nome": "Cliente",
            "senhaHash": auth.hash_senha("provisoria123"),
            "senhaProvisoria": True,
        }
    )
    with pytest.raises(HTTPException) as erro:
        await auth.trocar_senha(
            prisma, usuario.id, TrocaSenhaIn(senha_atual="chute-errado", senha_nova="outra-senha")
        )
    assert erro.value.status_code == 401

    # Nada mudou: continua provisória, com a senha antiga.
    me = await auth.obter_me(prisma, usuario.id)
    assert me.senha_provisoria is True


async def test_nova_senha_igual_a_atual_e_recusada(prisma):
    usuario = await prisma.usuario.create(
        data={
            "email": "cliente@x.com",
            "nome": "Cliente",
            "senhaHash": auth.hash_senha("mesma-senha1"),
            "senhaProvisoria": True,
        }
    )
    with pytest.raises(HTTPException) as erro:
        await auth.trocar_senha(
            prisma,
            usuario.id,
            TrocaSenhaIn(senha_atual="mesma-senha1", senha_nova="mesma-senha1"),
        )
    assert erro.value.status_code == 422


async def test_nova_senha_curta_e_recusada_pelo_schema():
    # A validação de tamanho mínimo é do Pydantic — nem chega ao serviço.
    with pytest.raises(ValueError):
        TrocaSenhaIn(senha_atual="qualquer", senha_nova="curta")


async def test_registrar_a_segunda_vez_nao_zera_a_senha_provisoria_de_outro(prisma):
    """Isolamento simples: trocar a senha de um usuário não mexe no outro."""
    a = await prisma.usuario.create(
        data={
            "email": "a@x.com", "nome": "A",
            "senhaHash": auth.hash_senha("senha-a-123"), "senhaProvisoria": True,
        }
    )
    b = await prisma.usuario.create(
        data={
            "email": "b@x.com", "nome": "B",
            "senhaHash": auth.hash_senha("senha-b-123"), "senhaProvisoria": True,
        }
    )

    await auth.trocar_senha(
        prisma, a.id, TrocaSenhaIn(senha_atual="senha-a-123", senha_nova="senha-a-nova")
    )

    assert (await auth.obter_me(prisma, a.id)).senha_provisoria is False
    assert (await auth.obter_me(prisma, b.id)).senha_provisoria is True
