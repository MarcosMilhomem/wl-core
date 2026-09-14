"""Documentos: orçamento, recibo e OS.

O conteúdo é congelado na emissão (nome do cliente, itens, preços) porque um orçamento
de março precisa continuar mostrando o preço de março. A marca, ao contrário, é lida na
renderização: trocar a logo deve atualizar até os documentos antigos.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timezone
from decimal import Decimal
from urllib.parse import quote

from fastapi import HTTPException, status
from prisma import Json

from app.core.relogio import agora
from app.core.tenancy import TenantDB
from app.modules.documentos import assinatura as sig
from app.modules.documentos.schemas import (
    AssinaturaOut,
    CompartilhamentoOut,
    DocumentoDePedidoIn,
    DocumentoIn,
    DocumentoOut,
    DocumentoDePedidoIn as _DePedido,  # noqa: F401 — mantém o nome visível no módulo
    TipoDocumento,
    VerificacaoOut,
)
from app.modules.documentos.template import Marca, brl, renderizar_html

CENTAVO = Decimal("0.01")

TITULOS_PADRAO = {
    TipoDocumento.ORCAMENTO: "Itens do orçamento",
    TipoDocumento.RECIBO: "Itens do recibo",
    TipoDocumento.ORDEM_SERVICO: "Serviços executados",
}


def _dt(d: date | None) -> datetime | None:
    return datetime.combine(d, time.min, tzinfo=timezone.utc) if d else None


def _documento_out(d) -> DocumentoOut:
    return DocumentoOut(
        id=d.id,
        tipo=TipoDocumento(d.tipo),
        numero=d.numero,
        titulo=d.titulo,
        cliente_id=d.clienteId,
        pedido_id=d.pedidoId,
        conteudo=d.conteudo,
        valido_ate=d.validoAte,
        criado_em=d.criadoEm,
        criado_por=d.criadoPor,
        assinatura=AssinaturaOut(
            assinado=bool(d.assinaturaHash),
            assinado_por=d.assinadoPor,
            assinado_em=d.assinadoEm,
            hash=d.assinaturaHash,
            codigo=sig.codigo_curto(d.assinaturaHash) if d.assinaturaHash else None,
        ),
    )


async def _proximo_numero(db: TenantDB, tipo: TipoDocumento) -> int:
    """Numeração por tipo e por empresa: o recibo 1 e o orçamento 1 coexistem."""
    ultimos = await db.documento.find_many(
        where={"tipo": tipo.value}, order={"numero": "desc"}, take=1
    )
    return (ultimos[0].numero + 1) if ultimos else 1


async def _snapshot_cliente(db: TenantDB, cliente_id: str | None) -> dict | None:
    if not cliente_id:
        return None
    cliente = await db.cliente.find_unique(where={"id": cliente_id})
    if cliente is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente não encontrado")
    return {
        "id": cliente.id,
        "nome": cliente.nome,
        "documento": cliente.documento,
        "telefone": cliente.telefone,
        "email": cliente.email,
    }


def _montar_conteudo(itens: list[dict], desconto: Decimal, observacao, cliente) -> dict:
    subtotal = sum((Decimal(str(i["subtotal"])) for i in itens), Decimal("0"))
    total = (subtotal - desconto).quantize(CENTAVO)
    if total < 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Desconto maior que o total")
    return {
        "cliente": cliente,
        "itens": itens,
        "subtotal": str(subtotal.quantize(CENTAVO)),
        "desconto": str(Decimal(desconto).quantize(CENTAVO)),
        "total": str(total),
        "observacao": observacao,
    }


async def criar_documento(db: TenantDB, dados: DocumentoIn, usuario_id: str) -> DocumentoOut:
    cliente = await _snapshot_cliente(db, dados.cliente_id)
    itens = [
        {
            "nome": i.nome,
            "quantidade": str(i.quantidade),
            "preco_unitario": str(i.preco_unitario.quantize(CENTAVO)),
            "subtotal": str((i.preco_unitario * i.quantidade).quantize(CENTAVO)),
        }
        for i in dados.itens
    ]
    criado = await db.documento.create(
        data={
            "tipo": dados.tipo.value,
            "numero": await _proximo_numero(db, dados.tipo),
            "clienteId": dados.cliente_id,
            "titulo": dados.titulo,
            "conteudo": Json(_montar_conteudo(itens, dados.desconto, dados.observacao, cliente)),
            "validoAte": _dt(dados.valido_ate),
            "criadoPor": usuario_id,
        }
    )
    return _documento_out(criado)


async def criar_de_pedido(
    db: TenantDB, pedido_id: str, dados: DocumentoDePedidoIn, usuario_id: str
) -> DocumentoOut:
    """Um toque a partir da venda: o recibo sai com os itens já congelados no pedido."""
    pedido = await db.pedido.find_unique(where={"id": pedido_id}, include={"itens": True})
    if pedido is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado")
    if pedido.status == "CANCELADO":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Pedido cancelado não gera documento"
        )

    cliente = await _snapshot_cliente(db, pedido.clienteId)
    itens = [
        {
            "nome": i.nome,
            "quantidade": str(i.quantidade),
            "preco_unitario": str(Decimal(i.precoUnitario).quantize(CENTAVO)),
            "subtotal": str(Decimal(i.subtotal).quantize(CENTAVO)),
        }
        for i in (pedido.itens or [])
    ]
    tipo = dados.tipo
    criado = await db.documento.create(
        data={
            "tipo": tipo.value,
            "numero": await _proximo_numero(db, tipo),
            "clienteId": pedido.clienteId,
            "pedidoId": pedido.id,
            "titulo": dados.titulo or f"Pedido {pedido.numero}",
            "conteudo": Json(
                _montar_conteudo(itens, Decimal(pedido.desconto), dados.observacao, cliente)
            ),
            "validoAte": _dt(dados.valido_ate),
            "criadoPor": usuario_id,
        }
    )
    return _documento_out(criado)


async def listar_documentos(
    db: TenantDB, tipo: TipoDocumento | None = None, cliente_id: str | None = None
) -> list[DocumentoOut]:
    where: dict = {}
    if tipo:
        where["tipo"] = tipo.value
    if cliente_id:
        where["clienteId"] = cliente_id
    linhas = await db.documento.find_many(where=where, order={"criadoEm": "desc"})
    return [_documento_out(d) for d in linhas]


async def _obter(db: TenantDB, documento_id: str):
    d = await db.documento.find_unique(where={"id": documento_id})
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Documento não encontrado")
    return d


async def obter_documento(db: TenantDB, documento_id: str) -> DocumentoOut:
    return _documento_out(await _obter(db, documento_id))


# ------------------------------------------------------------------ assinatura --
async def assinar(db: TenantDB, documento_id: str, usuario_id: str, prisma) -> DocumentoOut:
    """Assina em nome de uma conta verificada. Conta não verificada não assina."""
    documento = await _obter(db, documento_id)
    if documento.assinaturaHash:
        raise HTTPException(status.HTTP_409_CONFLICT, "Documento já assinado")

    usuario = await prisma.usuario.find_unique(where={"id": usuario_id})
    if usuario is None or not usuario.verificado:
        # O valor da assinatura vem de estar presa a uma identidade confirmada;
        # assinar com conta não verificada esvaziaria a garantia.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Assinatura exige conta verificada",
        )

    # Arredondado à precisão que o Postgres grava — senão a verificação falharia
    # sempre, mesmo sem nenhuma adulteração (ver assinatura.precisao_de_persistencia).
    quando = sig.precisao_de_persistencia(agora())
    hash_ = sig.calcular_hash(
        tenant_id=documento.tenantId,
        tipo=documento.tipo,
        numero=documento.numero,
        titulo=documento.titulo,
        conteudo=documento.conteudo,
        assinado_por=usuario_id,
        assinado_em=quando,
    )
    await db.documento.update(
        where={"id": documento_id},
        data={"assinaturaHash": hash_, "assinadoEm": quando, "assinadoPor": usuario_id},
    )
    return await obter_documento(db, documento_id)


async def verificar_assinatura(db: TenantDB, documento_id: str) -> VerificacaoOut:
    documento = await _obter(db, documento_id)
    resultado = sig.verificar(documento, documento.assinaturaHash)
    return VerificacaoOut(
        valida=resultado.valida,
        motivo=resultado.motivo,
        assinado_por=documento.assinadoPor,
        assinado_em=documento.assinadoEm,
        codigo=sig.codigo_curto(documento.assinaturaHash) if documento.assinaturaHash else None,
    )


# --------------------------------------------------------------- renderização --
async def _marca_da_empresa(db: TenantDB) -> Marca:
    cfg = await db.empresaconfig.find_first()
    if cfg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa sem configuração de marca")
    return Marca(
        nome_exibicao=cfg.nomeExibicao,
        accent=cfg.brandAccent,
        on_accent=cfg.brandOnAccent,
        logo_url=cfg.logoUrl,
    )


async def renderizar(db: TenantDB, documento_id: str, prisma) -> str:
    """HTML do documento com a marca da empresa aplicada agora, não na emissão."""
    documento = await _obter(db, documento_id)
    marca = await _marca_da_empresa(db)

    dados_assinatura = None
    if documento.assinaturaHash and documento.assinadoPor:
        autor = await prisma.usuario.find_unique(where={"id": documento.assinadoPor})
        dados_assinatura = {
            "nome": autor.nome if autor else "Conta removida",
            "email": autor.email if autor else "",
            "em": documento.assinadoEm,
            "hash": documento.assinaturaHash,
            "codigo": sig.codigo_curto(documento.assinaturaHash),
        }

    return renderizar_html(
        tipo=documento.tipo,
        numero=documento.numero,
        titulo=documento.titulo,
        conteudo=documento.conteudo,
        marca=marca,
        criado_em=documento.criadoEm,
        valido_ate=documento.validoAte,
        assinatura=dados_assinatura,
    )


async def gerar_pdf(db: TenantDB, documento_id: str, prisma) -> bytes:
    from app.modules.documentos.pdf import html_para_pdf

    return html_para_pdf(await renderizar(db, documento_id, prisma))


# ------------------------------------------------------------- compartilhamento --
def _so_digitos(telefone: str) -> str:
    return re.sub(r"\D", "", telefone or "")


def normalizar_telefone_br(telefone: str | None) -> str | None:
    """Formato que o WhatsApp aceita: 55 + DDD + número, só dígitos."""
    numero = _so_digitos(telefone or "")
    if not numero:
        return None
    if numero.startswith("55") and len(numero) in (12, 13):
        return numero
    if len(numero) in (10, 11):  # DDD + número, sem país
        return "55" + numero
    return numero or None


async def compartilhamento(
    db: TenantDB, documento_id: str, base_url: str
) -> CompartilhamentoOut:
    """Monta o link do WhatsApp — quem aperta enviar é a pessoa, não o sistema.

    Uma integração que dispara a mensagem sozinha precisaria da API de negócios do
    WhatsApp (paga, com aprovação de template) e mandaria mensagem em nome do cliente
    sem ele ver o texto. O link abre a conversa com tudo escrito e ele confirma.
    """
    documento = await _obter(db, documento_id)
    marca = await _marca_da_empresa(db)

    rotulo = {"ORCAMENTO": "orçamento", "RECIBO": "recibo", "ORDEM_SERVICO": "ordem de serviço"}[
        documento.tipo
    ]
    total = brl(documento.conteudo.get("total", 0))
    url_pdf = f"{base_url.rstrip('/')}/documentos/{documento.id}/pdf"

    cliente = documento.conteudo.get("cliente") or {}
    nome = (cliente.get("nome") or "").split(" ")[0]
    saudacao = f"Olá, {nome}! " if nome else "Olá! "

    mensagem = (
        f"{saudacao}Segue o {rotulo} nº {documento.numero} de {marca.nome_exibicao}"
        f" no valor de {total}.\n{url_pdf}"
    )
    telefone = normalizar_telefone_br(cliente.get("telefone"))

    destino = f"https://wa.me/{telefone}" if telefone else "https://wa.me/"
    return CompartilhamentoOut(
        url_whatsapp=f"{destino}?text={quote(mensagem)}",
        mensagem=mensagem,
        telefone=telefone,
        url_pdf=url_pdf,
    )
