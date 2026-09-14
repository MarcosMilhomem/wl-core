"""Financeiro: categorias livres, lançamentos e recorrência.

A regra central da fase: um lançamento marcado como recorrente gera as ocorrências
seguintes sozinho, sem relançamento manual — e o job que faz isso pode rodar duas vezes
no mesmo dia sem duplicar nada.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status

from app.core.relogio import hoje
from app.core.tenancy import TenantDB
from app.modules.financeiro.recorrencia import Frequencia, ocorrencias_ate, proxima_data
from app.modules.financeiro.schemas import (
    CategoriaIn,
    CategoriaOut,
    DevedorOut,
    LancamentoDevedorOut,
    LancamentoIn,
    LancamentoOut,
    LinhaResumo,
    MaterializacaoOut,
    ResumoOut,
    TipoLancamento,
)

SEM_CATEGORIA = "Sem categoria"


def _dt(d: date) -> datetime:
    """Data de competência à meia-noite UTC — o dia é o que importa, não a hora."""
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _fim_do_dia_exclusivo(d: date) -> datetime:
    """Meia-noite do dia seguinte, para usar com `lt` num filtro de período.

    Um lançamento manual nasce à meia-noite (`_dt`), mas o de uma venda nasce na hora
    real da venda (`agora()`, ver vendas/service.py). Filtrar "até `fim`" com
    `lte: _dt(fim)` (meia-noite do próprio `fim`) excluiria qualquer venda feita depois
    da meia-noite daquele dia — ou seja, quase toda venda do próprio dia, todos os dias.
    """
    return _dt(d) + timedelta(days=1)


def _para_date(v) -> date:
    return v.date() if isinstance(v, datetime) else v


def _lancamento_out(l) -> LancamentoOut:
    return LancamentoOut(
        id=l.id,
        descricao=l.descricao,
        valor=l.valor,
        tipo=TipoLancamento(l.tipo),
        data=l.data,
        pago=l.pago,
        categoria_id=l.categoriaId,
        pedido_id=l.pedidoId,
        frequencia=Frequencia(l.frequencia) if l.frequencia else None,
        proxima_ocorrencia=l.proximaOcorrencia,
        recorrencia_ate=l.recorrenciaAte,
        recorrencia_origem_id=l.recorrenciaOrigemId,
    )


def _categoria_out(c) -> CategoriaOut:
    return CategoriaOut(id=c.id, nome=c.nome, tipo=TipoLancamento(c.tipo), cor=c.cor)


# -------------------------------------------------------------- categorias ----
async def listar_categorias(db: TenantDB, tipo: TipoLancamento | None = None) -> list[CategoriaOut]:
    where: dict = {}
    if tipo:
        where["tipo"] = tipo.value
    linhas = await db.categoria.find_many(where=where, order={"nome": "asc"})
    return [_categoria_out(c) for c in linhas]


async def criar_categoria(db: TenantDB, dados: CategoriaIn) -> CategoriaOut:
    existente = await db.categoria.find_first(
        where={"nome": dados.nome, "tipo": dados.tipo.value}
    )
    if existente is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Já existe categoria {dados.nome} deste tipo"
        )
    criada = await db.categoria.create(
        data={"nome": dados.nome, "tipo": dados.tipo.value, "cor": dados.cor}
    )
    return _categoria_out(criada)


async def obter_categoria(db: TenantDB, categoria_id: str):
    c = await db.categoria.find_unique(where={"id": categoria_id})
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")
    return c


async def atualizar_categoria(
    db: TenantDB, categoria_id: str, dados: CategoriaIn
) -> CategoriaOut:
    await obter_categoria(db, categoria_id)
    atualizada = await db.categoria.update(
        where={"id": categoria_id},
        data={"nome": dados.nome, "tipo": dados.tipo.value, "cor": dados.cor},
    )
    return _categoria_out(atualizada)


async def excluir_categoria(db: TenantDB, categoria_id: str) -> None:
    """Só sai se estiver vazia — apagar categoria em uso reescreveria o histórico."""
    await obter_categoria(db, categoria_id)
    em_uso = await db.lancamentofinanceiro.count(where={"categoriaId": categoria_id})
    if em_uso:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Categoria tem {em_uso} lançamento(s); mova-os antes de excluir",
        )
    await db.categoria.delete(where={"id": categoria_id})


# ------------------------------------------------------------- lançamentos ----
async def criar_lancamento(db: TenantDB, dados: LancamentoIn) -> LancamentoOut:
    if dados.categoria_id:
        categoria = await obter_categoria(db, dados.categoria_id)
        if categoria.tipo != dados.tipo.value:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Categoria é de {categoria.tipo}, lançamento é de {dados.tipo.value}",
            )

    payload: dict = {
        "descricao": dados.descricao,
        "valor": dados.valor,
        "tipo": dados.tipo.value,
        "data": _dt(dados.data),
        "pago": dados.pago,
        "categoriaId": dados.categoria_id,
    }
    if dados.frequencia:
        # Este lançamento é a primeira ocorrência e o molde das próximas.
        payload |= {
            "frequencia": dados.frequencia.value,
            "diaAncora": dados.data.day,
            "recorrenciaAte": _dt(dados.recorrencia_ate) if dados.recorrencia_ate else None,
            "proximaOcorrencia": _dt(
                proxima_data(dados.data, dados.frequencia, dados.data.day)
            ),
        }
    return _lancamento_out(await db.lancamentofinanceiro.create(data=payload))


async def listar_lancamentos(
    db: TenantDB,
    inicio: date | None = None,
    fim: date | None = None,
    tipo: TipoLancamento | None = None,
    categoria_id: str | None = None,
) -> list[LancamentoOut]:
    where: dict = {}
    if inicio and fim:
        where["data"] = {"gte": _dt(inicio), "lt": _fim_do_dia_exclusivo(fim)}
    elif inicio:
        where["data"] = {"gte": _dt(inicio)}
    elif fim:
        where["data"] = {"lt": _fim_do_dia_exclusivo(fim)}
    if tipo:
        where["tipo"] = tipo.value
    if categoria_id:
        where["categoriaId"] = categoria_id
    linhas = await db.lancamentofinanceiro.find_many(where=where, order={"data": "desc"})
    return [_lancamento_out(l) for l in linhas]


async def obter_lancamento(db: TenantDB, lancamento_id: str) -> LancamentoOut:
    l = await db.lancamentofinanceiro.find_unique(where={"id": lancamento_id})
    if l is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lançamento não encontrado")
    return _lancamento_out(l)


async def marcar_pago(db: TenantDB, lancamento_id: str, pago: bool) -> LancamentoOut:
    await obter_lancamento(db, lancamento_id)
    await db.lancamentofinanceiro.update(where={"id": lancamento_id}, data={"pago": pago})
    return await obter_lancamento(db, lancamento_id)


async def excluir_lancamento(db: TenantDB, lancamento_id: str) -> None:
    lancamento = await obter_lancamento(db, lancamento_id)
    if lancamento.pedido_id:
        # Lançamento de venda pertence à venda: cancelar o pedido é o caminho.
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Lançamento veio de uma venda; cancele o pedido para removê-lo",
        )
    await db.lancamentofinanceiro.delete(where={"id": lancamento_id})


async def encerrar_recorrencia(db: TenantDB, lancamento_id: str) -> LancamentoOut:
    """Para de gerar dali em diante. As ocorrências já materializadas continuam de pé."""
    lancamento = await obter_lancamento(db, lancamento_id)
    if not lancamento.frequencia:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lançamento não é recorrente")
    await db.lancamentofinanceiro.update(
        where={"id": lancamento_id}, data={"proximaOcorrencia": None}
    )
    return await obter_lancamento(db, lancamento_id)


# -------------------------------------------------------------- recorrência ----
async def materializar_recorrencias(db: TenantDB, ate: date | None = None) -> MaterializacaoOut:
    """Gera as ocorrências vencidas de todos os lançamentos recorrentes da empresa.

    Idempotente: a unique `(tenantId, recorrenciaOrigemId, data)` impede a segunda
    execução de duplicar, e o avanço de `proximaOcorrencia` faz com que ela nem tente.
    Rodar de novo no mesmo dia gera zero.
    """
    ate = ate or hoje()
    limite = _dt(ate)

    moldes = await db.lancamentofinanceiro.find_many(
        where={"proximaOcorrencia": {"lte": limite, "not": None}}
    )

    geradas = 0
    for molde in moldes:
        if not molde.frequencia:
            continue
        frequencia = Frequencia(molde.frequencia)
        fim = _para_date(molde.recorrenciaAte) if molde.recorrenciaAte else None

        datas = ocorrencias_ate(
            inicio=_para_date(molde.proximaOcorrencia),
            frequencia=frequencia,
            ate=ate,
            dia_ancora=molde.diaAncora,
            limite=fim,
        )

        for quando in datas:
            ja_existe = await db.lancamentofinanceiro.find_first(
                where={"recorrenciaOrigemId": molde.id, "data": _dt(quando)}
            )
            if ja_existe is not None:
                continue  # cinto e suspensório: a unique já garantiria
            await db.lancamentofinanceiro.create(
                data={
                    "descricao": molde.descricao,
                    "valor": molde.valor,
                    "tipo": molde.tipo,
                    "data": _dt(quando),
                    # Ocorrência futura nasce em aberto: ninguém pagou ainda.
                    "pago": False,
                    "categoriaId": molde.categoriaId,
                    "recorrenciaOrigemId": molde.id,
                }
            )
            geradas += 1

        ultima = datas[-1] if datas else _para_date(molde.proximaOcorrencia)
        seguinte = proxima_data(ultima, frequencia, molde.diaAncora)
        await db.lancamentofinanceiro.update(
            where={"id": molde.id},
            data={
                # Passou do fim da recorrência: encerra em vez de agendar para sempre.
                "proximaOcorrencia": None if (fim and seguinte > fim) else _dt(seguinte)
            },
        )

    return MaterializacaoOut(geradas=geradas, ate=ate)


# ------------------------------------------------------------------ resumo ----
async def resumo(db: TenantDB, inicio: date, fim: date) -> ResumoOut:
    """Números do período e a quebra por categoria que alimenta o gráfico."""
    lancamentos = await db.lancamentofinanceiro.find_many(
        where={"data": {"gte": _dt(inicio), "lt": _fim_do_dia_exclusivo(fim)}}
    )
    categorias = {c.id: c for c in await db.categoria.find_many()}

    receitas = despesas = a_receber = a_pagar = Decimal("0")
    acumulado: dict[str | None, dict] = {}

    for l in lancamentos:
        valor = Decimal(l.valor)
        if l.tipo == "RECEITA":
            receitas += valor
            if not l.pago:
                a_receber += valor
        else:
            despesas += valor
            if not l.pago:
                a_pagar += valor

        chave = (l.categoriaId, l.tipo)
        cat = categorias.get(l.categoriaId)
        linha = acumulado.setdefault(
            chave,
            {
                "categoria_id": l.categoriaId,
                "categoria_nome": cat.nome if cat else SEM_CATEGORIA,
                "cor": cat.cor if cat else "#c3c8d2",
                "tipo": TipoLancamento(l.tipo),
                "total": Decimal("0"),
                "quantidade": 0,
            },
        )
        linha["total"] += valor
        linha["quantidade"] += 1

    por_categoria = sorted(
        (LinhaResumo(**linha) for linha in acumulado.values()),
        key=lambda x: x.total,
        reverse=True,
    )

    return ResumoOut(
        inicio=inicio,
        fim=fim,
        receitas=receitas,
        despesas=despesas,
        saldo=receitas - despesas,
        a_receber=a_receber,
        a_pagar=a_pagar,
        por_categoria=por_categoria,
    )


async def devedores(db: TenantDB) -> list[DevedorOut]:
    """Quem esta devendo, agrupado por cliente - nao so o total de 'a receber'.

    O fiado vira lancamento com `pedidoId`, e o pedido carrega `clienteId`: o dado ja
    existia desde a Fase 1, so nunca tinha sido montado nesta forma. So entra aqui
    lancamento de RECEITA nao pago com pedido vinculado a cliente - despesa em aberto
    e' "a pagar", nao "a receber", e lancamento avulso sem pedido nao tem devedor para
    cobrar (a tela de lancamentos ja mostra "EM ABERTO" para esse caso).

    Monta em tres buscas planas (lancamento -> pedido -> cliente) em vez de `include`
    aninhado: o fake usado nos testes sem banco so expande um nivel de relacao, e tres
    buscas com "in" custam o mesmo round-trip que um include aninhado custaria.
    """
    pendentes = await db.lancamentofinanceiro.find_many(
        where={"tipo": "RECEITA", "pago": False, "pedidoId": {"not": None}},
        order={"data": "asc"},
    )
    if not pendentes:
        return []

    pedido_ids = sorted({l.pedidoId for l in pendentes if l.pedidoId})
    pedidos = await db.pedido.find_many(where={"id": {"in": pedido_ids}})
    pedido_por_id = {p.id: p for p in pedidos}

    cliente_ids = sorted({p.clienteId for p in pedidos if p.clienteId})
    clientes = await db.cliente.find_many(where={"id": {"in": cliente_ids}})
    cliente_por_id = {c.id: c for c in clientes}

    agrupado: dict[str, dict] = {}
    for l in pendentes:
        pedido = pedido_por_id.get(l.pedidoId)
        cliente = cliente_por_id.get(pedido.clienteId) if pedido and pedido.clienteId else None
        if cliente is None:
            # Pedido apagado ou sem cliente vinculado: nao ha a quem cobrar.
            continue
        grupo = agrupado.setdefault(
            cliente.id,
            {
                "cliente_id": cliente.id,
                "cliente_nome": cliente.nome,
                "cliente_telefone": cliente.telefone,
                "total": Decimal("0"),
                "lancamentos": [],
            },
        )
        grupo["total"] += Decimal(l.valor)
        grupo["lancamentos"].append(
            LancamentoDevedorOut(
                id=l.id,
                descricao=l.descricao,
                valor=l.valor,
                data=l.data,
                pedido_id=pedido.id if pedido else None,
                pedido_numero=pedido.numero if pedido else None,
            )
        )

    return sorted(
        (DevedorOut(**g) for g in agrupado.values()),
        key=lambda d: d.total,
        reverse=True,
    )
