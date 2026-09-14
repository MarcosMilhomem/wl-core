from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import HTMLResponse, Response

from app.core.deps import EmpresaAtivaDep, PrismaDep, TenantDBDep, exige_modulo
from app.modules.documentos import service
from app.modules.documentos.schemas import (
    CompartilhamentoOut,
    DocumentoDePedidoIn,
    DocumentoIn,
    DocumentoOut,
    TipoDocumento,
    VerificacaoOut,
)

router = APIRouter(
    prefix="/documentos", tags=["documentos"], dependencies=[Depends(exige_modulo("documentos"))]
)


@router.get("/", response_model=list[DocumentoOut])
async def listar(
    db: TenantDBDep,
    tipo: TipoDocumento | None = Query(default=None),
    cliente_id: str | None = Query(default=None),
):
    return await service.listar_documentos(db, tipo, cliente_id)


@router.post("/", response_model=DocumentoOut, status_code=status.HTTP_201_CREATED)
async def criar(dados: DocumentoIn, db: TenantDBDep, ident: EmpresaAtivaDep):
    return await service.criar_documento(db, dados, ident.usuario_id)


@router.post(
    "/de-pedido/{pedido_id}", response_model=DocumentoOut, status_code=status.HTTP_201_CREATED
)
async def criar_de_pedido(
    pedido_id: str, dados: DocumentoDePedidoIn, db: TenantDBDep, ident: EmpresaAtivaDep
):
    """Recibo a partir de uma venda fechada — o caminho de menos toques."""
    return await service.criar_de_pedido(db, pedido_id, dados, ident.usuario_id)


@router.get("/{documento_id}", response_model=DocumentoOut)
async def obter(documento_id: str, db: TenantDBDep):
    return await service.obter_documento(db, documento_id)


@router.post("/{documento_id}/assinar", response_model=DocumentoOut)
async def assinar(documento_id: str, db: TenantDBDep, ident: EmpresaAtivaDep, prisma: PrismaDep):
    """Hash do conteúdo + carimbo da conta verificada. Não é ICP-Brasil."""
    return await service.assinar(db, documento_id, ident.usuario_id, prisma)


@router.get("/{documento_id}/verificar", response_model=VerificacaoOut)
async def verificar(documento_id: str, db: TenantDBDep):
    """Recalcula o hash e compara: acusa alteração feita depois da assinatura."""
    return await service.verificar_assinatura(db, documento_id)


@router.get("/{documento_id}/html", response_class=HTMLResponse)
async def html(documento_id: str, db: TenantDBDep, prisma: PrismaDep):
    """O mesmo conteúdo do PDF, para pré-visualizar e para ambientes sem WeasyPrint."""
    return HTMLResponse(await service.renderizar(db, documento_id, prisma))


@router.get("/{documento_id}/pdf")
async def pdf(documento_id: str, db: TenantDBDep, prisma: PrismaDep):
    documento = await service.obter_documento(db, documento_id)
    conteudo = await service.gerar_pdf(db, documento_id, prisma)
    nome = f"{documento.tipo.value.lower()}-{documento.numero}.pdf"
    return Response(
        content=conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nome}"'},
    )


@router.get("/{documento_id}/compartilhar", response_model=CompartilhamentoOut)
async def compartilhar(documento_id: str, db: TenantDBDep, request: Request):
    """Devolve o link do WhatsApp com a mensagem pronta.

    A API não dispara a mensagem: quem aperta enviar é a pessoa, vendo o texto antes.
    """
    return await service.compartilhamento(db, documento_id, str(request.base_url))
