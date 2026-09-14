"""Regras de autenticação e de escolha da empresa ativa.

Toda emissão de token passa por `_empresas_do_usuario`: o vínculo é conferido no banco,
nunca assumido a partir do que o cliente mandou.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from prisma import Prisma

from app.core.security import conferir_senha, criar_access_token, hash_senha
from app.modules.auth.schemas import EmpresaResumo, LoginIn, MeOut, RegistroIn, TokenOut, TrocaSenhaIn

MODULOS_PADRAO = ["catalogo", "vendas", "financeiro", "documentos"]


async def _empresas_do_usuario(prisma: Prisma, usuario_id: str) -> list[EmpresaResumo]:
    vinculos = await prisma.usuarioempresa.find_many(
        where={"usuarioId": usuario_id}, include={"empresa": True}
    )
    return [
        EmpresaResumo(id=v.empresaId, nome=v.empresa.nome, papel=v.papel)
        for v in vinculos
        if v.empresa and v.empresa.ativa
    ]


def _montar_token(
    usuario_id: str,
    empresas: list[EmpresaResumo],
    ativa_id: str | None,
    plataforma_admin: bool = False,
) -> TokenOut:
    ativa = next((e for e in empresas if e.id == ativa_id), None)
    if ativa is None and empresas:
        ativa = empresas[0]
    token = criar_access_token(
        usuario_id=usuario_id,
        tenant_id=ativa.id if ativa else None,
        papel=ativa.papel if ativa else None,
        plataforma_admin=plataforma_admin,
    )
    return TokenOut(
        access_token=token,
        empresa_ativa=ativa,
        empresas=empresas,
        plataforma_admin=plataforma_admin,
    )


async def registrar(prisma: Prisma, dados: RegistroIn) -> TokenOut:
    if await prisma.usuario.find_unique(where={"email": dados.email.lower()}):
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já cadastrado")

    async with prisma.tx() as tx:
        usuario = await tx.usuario.create(
            data={
                "email": dados.email.lower(),
                "nome": dados.nome,
                "senhaHash": hash_senha(dados.senha),
            }
        )
        empresa = await tx.empresa.create(data={"nome": dados.nome_empresa})
        await tx.usuarioempresa.create(
            data={"usuarioId": usuario.id, "empresaId": empresa.id, "papel": "PROPRIETARIO"}
        )
        # Marca padrão: o cliente troca depois na tela de configuração (Fase 4).
        await tx.empresaconfig.create(
            data={"tenantId": empresa.id, "nomeExibicao": dados.nome_empresa}
        )
        await tx.empresamodulo.create_many(
            data=[{"tenantId": empresa.id, "modulo": m, "ativo": True} for m in MODULOS_PADRAO]
        )

    empresas = await _empresas_do_usuario(prisma, usuario.id)
    return _montar_token(usuario.id, empresas, empresa.id, usuario.plataformaAdmin)


async def login(prisma: Prisma, dados: LoginIn) -> TokenOut:
    usuario = await prisma.usuario.find_unique(where={"email": dados.email.lower()})
    # Mesma resposta para e-mail inexistente e senha errada — não confirmamos cadastros.
    if usuario is None or not usuario.ativo or not conferir_senha(dados.senha, usuario.senhaHash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciais inválidas")

    empresas = await _empresas_do_usuario(prisma, usuario.id)
    return _montar_token(usuario.id, empresas, None, usuario.plataformaAdmin)


async def obter_me(prisma: Prisma, usuario_id: str) -> MeOut:
    usuario = await prisma.usuario.find_unique(where={"id": usuario_id})
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    return MeOut(
        id=usuario.id,
        nome=usuario.nome,
        email=usuario.email,
        verificado=usuario.verificado,
        senha_provisoria=usuario.senhaProvisoria,
    )


async def trocar_senha(prisma: Prisma, usuario_id: str, dados: TrocaSenhaIn) -> None:
    usuario = await prisma.usuario.find_unique(where={"id": usuario_id})
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    if not conferir_senha(dados.senha_atual, usuario.senhaHash):
        # Mesmo formato de erro do login: não confirma se a senha atual "quase" bateu.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Senha atual incorreta")
    if dados.senha_nova == dados.senha_atual:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A nova senha precisa ser diferente da atual")

    await prisma.usuario.update(
        where={"id": usuario_id},
        data={
            "senhaHash": hash_senha(dados.senha_nova),
            # Sai do estado provisório para sempre: mesmo que troque de novo depois,
            # essa senha já não é a entregue pelo fornecedor.
            "senhaProvisoria": False,
            "senhaAlteradaEm": datetime.now(timezone.utc),
        },
    )


async def trocar_empresa(prisma: Prisma, usuario_id: str, empresa_id: str) -> TokenOut:
    empresas = await _empresas_do_usuario(prisma, usuario_id)
    if not any(e.id == empresa_id for e in empresas):
        # 404 e não 403: não revelamos que a empresa existe para quem não participa dela.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada")
    usuario = await prisma.usuario.find_unique(where={"id": usuario_id})
    return _montar_token(
        usuario_id, empresas, empresa_id, bool(usuario and usuario.plataformaAdmin)
    )
