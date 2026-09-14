"""Administração do parque de empresas — o lado do fornecedor.

Tudo aqui passa pelo `PlataformaDB`, que alcança empresas mas não o negócio delas
(ADR 0014). Toda ação que altera a empresa de um cliente deixa rastro em `LogPlataforma`.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from prisma import Json

from app.core.plataforma import PlataformaDB
from app.core.relogio import agora, hoje
from app.core.security import hash_senha
from app.modules.plataforma.schemas import (
    CobrancaOut,
    ContaCriadaOut,
    ContratoIn,
    EmpresaResumoPlataforma,
    GeracaoCobrancaOut,
    LogOut,
    NovoClienteIn,
    PanoramaOut,
    PlanoIn,
    PlanoOut,
    SituacaoEmpresa,
    StatusCobranca,
)
from app.modules.whitelabel.service import MODULOS_CONHECIDOS

CENTAVO = Decimal("0.01")

#: Situações em que a empresa continua podendo usar o sistema.
SITUACOES_LIBERADAS = {SituacaoEmpresa.TESTE, SituacaoEmpresa.ATIVA, SituacaoEmpresa.INADIMPLENTE}


def _dt(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


async def registrar(
    db: PlataformaDB, autor_id: str, acao: str, tenant_id: str | None, detalhe: dict | None = None
) -> None:
    """Rastro de ação administrativa. Chamado por toda operação que muda algo.

    `detalhe` só entra no payload quando existe: o cliente Prisma não sabe distinguir
    "grave NULL neste Json" de "não toque neste campo" quando o valor é `None` — omitir
    a chave é o único jeito de deixar a coluna vazia sem o engine reclamar.
    """
    dados: dict = {"autorId": autor_id, "tenantId": tenant_id, "acao": acao}
    if detalhe is not None:
        # O cliente Prisma exige o wrapper para campo Json — um dict puro é
        # ambíguo com um input de relação aninhada e o engine recusa a escrita.
        dados["detalhe"] = Json(detalhe)
    await db.logplataforma.create(data=dados)


# ------------------------------------------------------------------- planos ----
async def listar_planos(db: PlataformaDB) -> list[PlanoOut]:
    linhas = await db.plano.find_many(order={"mensalidade": "asc"})
    return [
        PlanoOut(
            id=p.id,
            nome=p.nome,
            mensalidade=p.mensalidade,
            setup=p.setup,
            modulos=list(p.modulos),
            ativo=p.ativo,
        )
        for p in linhas
    ]


async def criar_plano(db: PlataformaDB, dados: PlanoIn) -> PlanoOut:
    desconhecidos = set(dados.modulos) - MODULOS_CONHECIDOS
    if desconhecidos:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Módulos que a base não tem: {sorted(desconhecidos)}",
        )
    if await db.plano.find_first(where={"nome": dados.nome}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe plano com esse nome")

    criado = await db.plano.create(
        data={
            "nome": dados.nome,
            "mensalidade": dados.mensalidade,
            "setup": dados.setup,
            "modulos": dados.modulos,
        }
    )
    return PlanoOut(
        id=criado.id,
        nome=criado.nome,
        mensalidade=criado.mensalidade,
        setup=criado.setup,
        modulos=list(criado.modulos),
        ativo=criado.ativo,
    )


# --------------------------------------------------------------- onboarding ----
async def criar_cliente(
    db: PlataformaDB, dados: NovoClienteIn, autor_id: str
) -> ContaCriadaOut:
    """Empresa, dono, marca, módulos e contrato numa transação só."""
    email = dados.email_responsavel.lower()
    if await db.usuario.find_unique(where={"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já cadastrado")
    if dados.documento and await db.empresa.find_first(where={"documento": dados.documento}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Documento já cadastrado")

    plano = None
    if dados.plano_id:
        plano = await db.plano.find_unique(where={"id": dados.plano_id})
        if plano is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado")

    # Módulos: o que veio no pedido, senão o do plano, senão a base inteira.
    modulos = dados.modulos if dados.modulos is not None else (list(plano.modulos) if plano else sorted(MODULOS_CONHECIDOS))
    desconhecidos = set(modulos) - MODULOS_CONHECIDOS
    if desconhecidos:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Módulos que a base não tem: {sorted(desconhecidos)}",
        )

    async with db.raw.tx() as tx:
        empresa = await tx.empresa.create(
            data={
                "nome": dados.nome_empresa,
                "documento": dados.documento,
                "situacao": dados.situacao.value,
            }
        )
        usuario = await tx.usuario.create(
            data={
                "email": email,
                "nome": dados.nome_responsavel,
                "senhaHash": hash_senha(dados.senha_provisoria),
                "senhaProvisoria": True,
            }
        )
        await tx.usuarioempresa.create(
            data={"usuarioId": usuario.id, "empresaId": empresa.id, "papel": "PROPRIETARIO"}
        )
        await tx.empresaconfig.create(
            data={
                "tenantId": empresa.id,
                "nomeExibicao": dados.nome_empresa,
                "logoUrl": dados.logo_url,
                "brandAccent": dados.brand_accent,
                "brandAccentSoft": dados.brand_accent_soft,
                "brandOnAccent": dados.brand_on_accent,
            }
        )
        # Todos os módulos conhecidos ganham linha: os não contratados ficam desligados,
        # e não ausentes, para que a tela mostre o que dá para vender depois.
        await tx.empresamodulo.create_many(
            data=[
                {"tenantId": empresa.id, "modulo": m, "ativo": m in modulos}
                for m in sorted(MODULOS_CONHECIDOS)
            ]
        )
        if plano is not None:
            await tx.assinatura.create(
                data={
                    "tenantId": empresa.id,
                    "planoId": plano.id,
                    "mensalidade": dados.mensalidade
                    if dados.mensalidade is not None
                    else plano.mensalidade,
                    "diaVencimento": dados.dia_vencimento,
                }
            )
        await tx.logplataforma.create(
            data={
                "autorId": autor_id,
                "tenantId": empresa.id,
                "acao": "EMPRESA_CRIADA",
                "detalhe": Json(
                    {
                        "nome": dados.nome_empresa,
                        "plano": plano.nome if plano else None,
                        "modulos": modulos,
                    }
                ),
            }
        )

    return ContaCriadaOut(
        empresa_id=empresa.id,
        usuario_id=usuario.id,
        nome_empresa=empresa.nome,
        email_responsavel=email,
        modulos_ativos=sorted(modulos),
        situacao=SituacaoEmpresa(empresa.situacao),
        primeiro_acesso=(
            f"Entregue ao cliente: e-mail {email} e a senha provisória combinada. "
            "Ele troca a senha no primeiro acesso."
        ),
    )


# ------------------------------------------------------------------ empresas ----
async def listar_empresas(
    db: PlataformaDB,
    situacao: SituacaoEmpresa | None = None,
    busca: str | None = None,
    empresa_id: str | None = None,
) -> list[EmpresaResumoPlataforma]:
    where: dict = {}
    if empresa_id:
        where["id"] = empresa_id
    if situacao:
        where["situacao"] = situacao.value
    if busca:
        where["nome"] = {"contains": busca, "mode": "insensitive"}

    empresas = await db.empresa.find_many(
        where=where,
        order={"criadaEm": "desc"},
        include={"config": True, "modulos": True, "usuarios": True, "assinatura": True},
    )

    saida: list[EmpresaResumoPlataforma] = []
    for e in empresas:
        assinatura = e.assinatura
        plano_nome = None
        if assinatura is not None:
            plano = await db.plano.find_unique(where={"id": assinatura.planoId})
            plano_nome = plano.nome if plano else None
            abertas = await db.cobranca.count(
                where={"assinaturaId": assinatura.id, "status": "PENDENTE"}
            )
        else:
            abertas = 0

        dono = await _proprietario(db, e.id)

        saida.append(
            EmpresaResumoPlataforma(
                id=e.id,
                nome=e.nome,
                documento=e.documento,
                situacao=SituacaoEmpresa(e.situacao),
                ativa=e.ativa,
                criada_em=e.criadaEm,
                nome_exibicao=e.config.nomeExibicao if e.config else None,
                brand_accent=e.config.brandAccent if e.config else None,
                modulos_ativos=sorted(m.modulo for m in (e.modulos or []) if m.ativo),
                usuarios=len(e.usuarios or []),
                plano=plano_nome,
                mensalidade=assinatura.mensalidade if assinatura else None,
                cobrancas_abertas=abertas,
                proprietario_verificado=bool(dono and dono.verificado),
            )
        )
    return saida


async def _obter_empresa(db: PlataformaDB, empresa_id: str):
    empresa = await db.empresa.find_unique(where={"id": empresa_id})
    if empresa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa não encontrada")
    return empresa


async def _proprietario(db: PlataformaDB, empresa_id: str):
    """A conta que responde pela empresa. É ela que a verificação alcança."""
    vinculo = await db.usuarioempresa.find_first(
        where={"empresaId": empresa_id, "papel": "PROPRIETARIO"},
        order={"criadoEm": "asc"},
    )
    if vinculo is None:
        return None
    return await db.usuario.find_unique(where={"id": vinculo.usuarioId})


async def verificar_conta(
    db: PlataformaDB, empresa_id: str, verificado: bool, motivo: str | None, autor_id: str
) -> EmpresaResumoPlataforma:
    """Liga ou desliga a verificação da conta do proprietário.

    Existe porque `Usuario.verificado` nasce `false` e o módulo de documentos recusa
    assinar sem ela: sem esta rota a assinatura seria uma funcionalidade que ninguém
    consegue usar em produção. Fica no painel do fornecedor de propósito — verificar
    identidade é ato de quem vende o sistema, não de quem o usa.
    """
    await _obter_empresa(db, empresa_id)
    dono = await _proprietario(db, empresa_id)
    if dono is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Empresa sem proprietário: não há conta para verificar"
        )

    await db.usuario.update(where={"id": dono.id}, data={"verificado": verificado})
    await registrar(
        db,
        autor_id,
        "CONTA_VERIFICADA" if verificado else "VERIFICACAO_REVOGADA",
        empresa_id,
        {"usuario_id": dono.id, "email": dono.email, "motivo": motivo},
    )
    return await obter_empresa(db, empresa_id)


async def alterar_situacao(
    db: PlataformaDB, empresa_id: str, situacao: SituacaoEmpresa, motivo: str | None, autor_id: str
) -> EmpresaResumoPlataforma:
    empresa = await _obter_empresa(db, empresa_id)
    anterior = empresa.situacao

    await db.empresa.update(
        where={"id": empresa_id},
        data={
            "situacao": situacao.value,
            # `ativa` acompanha: suspensa ou cancelada não entra mais.
            "ativa": situacao in SITUACOES_LIBERADAS,
        },
    )
    await registrar(
        db,
        autor_id,
        "EMPRESA_SITUACAO_ALTERADA",
        empresa_id,
        {"de": anterior, "para": situacao.value, "motivo": motivo},
    )
    return await obter_empresa(db, empresa_id)


async def obter_empresa(db: PlataformaDB, empresa_id: str) -> EmpresaResumoPlataforma:
    await _obter_empresa(db, empresa_id)
    resumos = await listar_empresas(db, empresa_id=empresa_id)
    return resumos[0]


async def alterar_modulo(
    db: PlataformaDB, empresa_id: str, modulo: str, ativo: bool, autor_id: str
) -> list[str]:
    await _obter_empresa(db, empresa_id)
    if modulo not in MODULOS_CONHECIDOS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Módulo '{modulo}' não existe na base")

    existente = await db.empresamodulo.find_first(
        where={"tenantId": empresa_id, "modulo": modulo}
    )
    if existente is None:
        await db.empresamodulo.create(
            data={"tenantId": empresa_id, "modulo": modulo, "ativo": ativo}
        )
    else:
        await db.empresamodulo.update(where={"id": existente.id}, data={"ativo": ativo})

    await registrar(db, autor_id, "MODULO_ALTERADO", empresa_id, {"modulo": modulo, "ativo": ativo})
    linhas = await db.empresamodulo.find_many(where={"tenantId": empresa_id, "ativo": True})
    return sorted(l.modulo for l in linhas)


async def definir_contrato(
    db: PlataformaDB, empresa_id: str, dados: ContratoIn, autor_id: str
) -> EmpresaResumoPlataforma:
    await _obter_empresa(db, empresa_id)
    plano = await db.plano.find_unique(where={"id": dados.plano_id})
    if plano is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado")

    valor = dados.mensalidade if dados.mensalidade is not None else plano.mensalidade
    existente = await db.assinatura.find_first(where={"tenantId": empresa_id})
    if existente is None:
        await db.assinatura.create(
            data={
                "tenantId": empresa_id,
                "planoId": plano.id,
                "mensalidade": valor,
                "diaVencimento": dados.dia_vencimento,
            }
        )
    else:
        await db.assinatura.update(
            where={"id": existente.id},
            data={
                "planoId": plano.id,
                "mensalidade": valor,
                "diaVencimento": dados.dia_vencimento,
            },
        )

    await registrar(
        db, autor_id, "PLANO_ALTERADO", empresa_id, {"plano": plano.nome, "mensalidade": str(valor)}
    )
    return await obter_empresa(db, empresa_id)


# ----------------------------------------------------------------- cobranças ----
def _vencimento(competencia: str, dia: int) -> date:
    ano, mes = (int(x) for x in competencia.split("-"))
    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


async def gerar_cobrancas(
    db: PlataformaDB, competencia: str | None, autor_id: str
) -> GeracaoCobrancaOut:
    """Uma cobrança por assinatura por competência.

    Idempotente pela unique `(assinaturaId, competencia)`: rodar duas vezes no mesmo mês
    não duplica — mesmo desenho da recorrência do financeiro (ADR 0008).
    """
    competencia = competencia or hoje().strftime("%Y-%m")
    assinaturas = await db.assinatura.find_many(where={"canceladaEm": None})

    geradas = puladas = 0
    for assinatura in assinaturas:
        empresa = await db.empresa.find_unique(where={"id": assinatura.tenantId})
        # Empresa em teste ainda não paga; cancelada e suspensa não devem mais.
        if empresa is None or empresa.situacao not in ("ATIVA", "INADIMPLENTE"):
            puladas += 1
            continue

        ja_existe = await db.cobranca.find_first(
            where={"assinaturaId": assinatura.id, "competencia": competencia}
        )
        if ja_existe is not None:
            puladas += 1
            continue

        await db.cobranca.create(
            data={
                "tenantId": assinatura.tenantId,
                "assinaturaId": assinatura.id,
                "competencia": competencia,
                "valor": assinatura.mensalidade,
                "vencimento": _dt(_vencimento(competencia, assinatura.diaVencimento)),
            }
        )
        geradas += 1
        await registrar(
            db,
            autor_id,
            "COBRANCA_GERADA",
            assinatura.tenantId,
            {"competencia": competencia, "valor": str(assinatura.mensalidade)},
        )

    return GeracaoCobrancaOut(competencia=competencia, geradas=geradas, puladas=puladas)


def _cobranca_out(c) -> CobrancaOut:
    return CobrancaOut(
        id=c.id,
        tenant_id=c.tenantId,
        competencia=c.competencia,
        valor=c.valor,
        vencimento=c.vencimento,
        status=StatusCobranca(c.status),
        paga_em=c.pagaEm,
        pix_copia_cola=c.pixCopiaCola,
    )


async def listar_cobrancas(
    db: PlataformaDB, empresa_id: str | None = None, status_filtro: StatusCobranca | None = None
) -> list[CobrancaOut]:
    where: dict = {}
    if empresa_id:
        where["tenantId"] = empresa_id
    if status_filtro:
        where["status"] = status_filtro.value
    linhas = await db.cobranca.find_many(where=where, order={"vencimento": "desc"})
    return [_cobranca_out(c) for c in linhas]


async def baixar_cobranca(db: PlataformaDB, cobranca_id: str, autor_id: str) -> CobrancaOut:
    """Baixa manual. O Pix é conferido fora do sistema até existir integração real."""
    cobranca = await db.cobranca.find_unique(where={"id": cobranca_id})
    if cobranca is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cobrança não encontrada")
    if cobranca.status == "PAGA":
        raise HTTPException(status.HTTP_409_CONFLICT, "Cobrança já baixada")

    await db.cobranca.update(
        where={"id": cobranca_id}, data={"status": "PAGA", "pagaEm": agora()}
    )
    await registrar(
        db, autor_id, "COBRANCA_BAIXADA", cobranca.tenantId, {"competencia": cobranca.competencia}
    )

    # Quitou tudo: a empresa volta a ficar em dia sozinha.
    abertas = await db.cobranca.count(
        where={"tenantId": cobranca.tenantId, "status": {"in": ["PENDENTE", "VENCIDA"]}}
    )
    if abertas == 0:
        empresa = await db.empresa.find_unique(where={"id": cobranca.tenantId})
        if empresa is not None and empresa.situacao == "INADIMPLENTE":
            await db.empresa.update(
                where={"id": empresa.id}, data={"situacao": "ATIVA", "ativa": True}
            )
            await registrar(
                db,
                autor_id,
                "EMPRESA_SITUACAO_ALTERADA",
                empresa.id,
                {"de": "INADIMPLENTE", "para": "ATIVA", "motivo": "cobranças quitadas"},
            )

    return _cobranca_out(await db.cobranca.find_unique(where={"id": cobranca_id}))


async def marcar_vencidas(db: PlataformaDB, autor_id: str) -> int:
    """Passa o pente nas pendentes vencidas e move a empresa para inadimplente."""
    limite = _dt(hoje())
    pendentes = await db.cobranca.find_many(
        where={"status": "PENDENTE", "vencimento": {"lt": limite}}
    )
    for cobranca in pendentes:
        await db.cobranca.update(where={"id": cobranca.id}, data={"status": "VENCIDA"})
        empresa = await db.empresa.find_unique(where={"id": cobranca.tenantId})
        if empresa is not None and empresa.situacao == "ATIVA":
            await db.empresa.update(
                where={"id": empresa.id}, data={"situacao": "INADIMPLENTE"}
            )
            await registrar(
                db,
                autor_id,
                "EMPRESA_SITUACAO_ALTERADA",
                empresa.id,
                {"de": "ATIVA", "para": "INADIMPLENTE", "motivo": "cobrança vencida"},
            )
    return len(pendentes)


# -------------------------------------------------------------------- visão ----
async def panorama(db: PlataformaDB) -> PanoramaOut:
    empresas = await db.empresa.find_many(include={"assinatura": True})
    por_situacao: dict[str, int] = {}
    receita = Decimal("0")
    for e in empresas:
        por_situacao[e.situacao] = por_situacao.get(e.situacao, 0) + 1
        if e.assinatura and e.situacao in ("ATIVA", "INADIMPLENTE"):
            receita += Decimal(e.assinatura.mensalidade)

    abertas = await db.cobranca.find_many(where={"status": {"in": ["PENDENTE", "VENCIDA"]}})
    return PanoramaOut(
        empresas=len(empresas),
        ativas=por_situacao.get("ATIVA", 0),
        em_teste=por_situacao.get("TESTE", 0),
        inadimplentes=por_situacao.get("INADIMPLENTE", 0),
        suspensas=por_situacao.get("SUSPENSA", 0),
        receita_mensal_contratada=receita.quantize(CENTAVO),
        cobrancas_abertas=len(abertas),
        valor_em_aberto=sum((Decimal(c.valor) for c in abertas), Decimal("0")).quantize(CENTAVO),
    )


async def listar_logs(db: PlataformaDB, empresa_id: str | None = None, limite: int = 50) -> list[LogOut]:
    where: dict = {}
    if empresa_id:
        where["tenantId"] = empresa_id
    linhas = await db.logplataforma.find_many(
        where=where, order={"criadoEm": "desc"}, take=limite, include={"autor": True, "empresa": True}
    )
    return [
        LogOut(
            id=l.id,
            acao=l.acao,
            tenant_id=l.tenantId,
            empresa=l.empresa.nome if l.empresa else None,
            autor=l.autor.nome if l.autor else None,
            detalhe=l.detalhe,
            criado_em=l.criadoEm,
        )
        for l in linhas
    ]
