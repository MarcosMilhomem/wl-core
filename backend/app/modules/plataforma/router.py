"""Rotas do fornecedor.

Toda rota aqui exige o claim `plat` no token E a flag no banco (ver `admin_de_plataforma`).
Quem não é admin de plataforma recebe 404 — a existência deste painel não se confirma
para quem não o administra.
"""
from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AdminPlataformaDep, PlataformaDBDep, admin_de_plataforma
from app.modules.plataforma import service
from app.modules.plataforma.schemas import (
    CobrancaOut,
    ContaCriadaOut,
    ContratoIn,
    EmpresaResumoPlataforma,
    GeracaoCobrancaOut,
    LogOut,
    ModuloIn,
    NovoClienteIn,
    PanoramaOut,
    PlanoIn,
    PlanoOut,
    SituacaoEmpresa,
    SituacaoIn,
    StatusCobranca,
    VerificacaoIn,
)

router = APIRouter(
    prefix="/plataforma",
    tags=["plataforma"],
    dependencies=[Depends(admin_de_plataforma)],
)


@router.get("/panorama", response_model=PanoramaOut)
async def panorama(db: PlataformaDBDep):
    """Contagens e receita contratada. Nenhum dado de negócio dos clientes."""
    return await service.panorama(db)


# ------------------------------------------------------------------- planos ----
@router.get("/planos", response_model=list[PlanoOut])
async def listar_planos(db: PlataformaDBDep):
    return await service.listar_planos(db)


@router.post("/planos", response_model=PlanoOut, status_code=status.HTTP_201_CREATED)
async def criar_plano(dados: PlanoIn, db: PlataformaDBDep):
    return await service.criar_plano(db, dados)


# ----------------------------------------------------------------- empresas ----
@router.get("/empresas", response_model=list[EmpresaResumoPlataforma])
async def listar_empresas(
    db: PlataformaDBDep,
    situacao: SituacaoEmpresa | None = Query(default=None),
    busca: str | None = Query(default=None),
):
    return await service.listar_empresas(db, situacao, busca)


@router.post("/empresas", response_model=ContaCriadaOut, status_code=status.HTTP_201_CREATED)
async def criar_cliente(dados: NovoClienteIn, db: PlataformaDBDep, ident: AdminPlataformaDep):
    """Sobe um cliente inteiro: empresa, dono, marca, módulos e contrato."""
    return await service.criar_cliente(db, dados, ident.usuario_id)


@router.get("/empresas/{empresa_id}", response_model=EmpresaResumoPlataforma)
async def obter_empresa(empresa_id: str, db: PlataformaDBDep):
    return await service.obter_empresa(db, empresa_id)


@router.put("/empresas/{empresa_id}/verificar", response_model=EmpresaResumoPlataforma)
async def verificar_conta(
    empresa_id: str, dados: VerificacaoIn, db: PlataformaDBDep, ident: AdminPlataformaDep
):
    """Verifica a conta do proprietário — é o que destrava assinar documento."""
    return await service.verificar_conta(
        db, empresa_id, dados.verificado, dados.motivo, ident.usuario_id
    )


@router.put("/empresas/{empresa_id}/situacao", response_model=EmpresaResumoPlataforma)
async def alterar_situacao(
    empresa_id: str, dados: SituacaoIn, db: PlataformaDBDep, ident: AdminPlataformaDep
):
    """Suspender, reativar, marcar inadimplente. Fica registrado com o motivo."""
    return await service.alterar_situacao(
        db, empresa_id, dados.situacao, dados.motivo, ident.usuario_id
    )


@router.put("/empresas/{empresa_id}/modulos/{modulo}", response_model=list[str])
async def alterar_modulo(
    empresa_id: str, modulo: str, dados: ModuloIn, db: PlataformaDBDep, ident: AdminPlataformaDep
):
    return await service.alterar_modulo(db, empresa_id, modulo, dados.ativo, ident.usuario_id)


@router.put("/empresas/{empresa_id}/contrato", response_model=EmpresaResumoPlataforma)
async def definir_contrato(
    empresa_id: str, dados: ContratoIn, db: PlataformaDBDep, ident: AdminPlataformaDep
):
    return await service.definir_contrato(db, empresa_id, dados, ident.usuario_id)


# ---------------------------------------------------------------- cobranças ----
@router.get("/cobrancas", response_model=list[CobrancaOut])
async def listar_cobrancas(
    db: PlataformaDBDep,
    empresa_id: str | None = Query(default=None),
    status_cobranca: StatusCobranca | None = Query(default=None),
):
    return await service.listar_cobrancas(db, empresa_id, status_cobranca)


@router.post("/cobrancas/gerar", response_model=GeracaoCobrancaOut)
async def gerar_cobrancas(
    db: PlataformaDBDep,
    ident: AdminPlataformaDep,
    competencia: str | None = Query(default=None, description="AAAA-MM; vazio = mês atual"),
):
    """Uma por assinatura ativa. Rodar duas vezes no mesmo mês não duplica."""
    return await service.gerar_cobrancas(db, competencia, ident.usuario_id)


@router.post("/cobrancas/{cobranca_id}/baixar", response_model=CobrancaOut)
async def baixar_cobranca(cobranca_id: str, db: PlataformaDBDep, ident: AdminPlataformaDep):
    """Baixa manual — o Pix é conferido fora até existir integração com o provedor."""
    return await service.baixar_cobranca(db, cobranca_id, ident.usuario_id)


@router.post("/cobrancas/marcar-vencidas", response_model=int)
async def marcar_vencidas(db: PlataformaDBDep, ident: AdminPlataformaDep):
    return await service.marcar_vencidas(db, ident.usuario_id)


# --------------------------------------------------------------------- logs ----
@router.get("/logs", response_model=list[LogOut])
async def listar_logs(
    db: PlataformaDBDep,
    empresa_id: str | None = Query(default=None),
    limite: int = Query(default=50, ge=1, le=200),
):
    """Rastro das ações administrativas sobre as empresas."""
    return await service.listar_logs(db, empresa_id, limite)
