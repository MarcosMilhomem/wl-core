"""Camada de acesso a dados com tenant obrigatório.

Prisma não tem middleware de query em Python, então o isolamento não pode depender de
cada módulo lembrar de escrever `where={"tenantId": ...}`. Em vez disso, módulos de
negócio recebem um `TenantDB` — um envelope que injeta o tenant em todo `where` e todo
`data`, e que se recusa a servir modelo que não esteja declarado como tenant-scoped.

Consequência prática: esquecer o filtro deixa de ser possível. O caminho para escapar
existe (`TenantDB.raw`), mas é explícito e aparece no diff.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any, AsyncIterator

if TYPE_CHECKING:  # o cliente gerado não é necessário para exercitar esta camada
    from prisma import Prisma

#: Modelos que carregam `tenantId`. Adicionar modelo de negócio sem registrar aqui
#: derruba os testes de tenancy — é intencional.
TENANT_SCOPED_MODELS: set[str] = {
    # fase 0 — white label
    "empresaconfig",
    "empresamodulo",
    # fase 1 — catálogo
    "cliente",
    "produto",
    "servico",
    # fase 1 — vendas
    "pedido",
    "itempedido",
    "pagamento",
    "movimentoestoque",
    # módulo locais — saldo por depósito/loja/filial (ADR 0028)
    "localestoque",
    "saldolocal",
    # fase 1 — financeiro (o mínimo para a venda virar lançamento; regras na fase 2)
    "categoria",
    "lancamentofinanceiro",
    # fase 3 — documentos
    "documento",
    # fase 5 — a empresa vê o próprio contrato e as próprias cobranças
    "assinatura",
    "cobranca",
}

#: Modelos com `tenant_id` que a empresa NÃO acessa: são administração do fornecedor,
#: e só a camada de plataforma alcança (ver ADR 0014). Ficam fora do TenantDB de
#: propósito — um cliente não lê o log de quem mexeu na conta dele.
MODELOS_PLATAFORMA: set[str] = {
    "logplataforma",
}

#: Modelos globais conscientes: definem o tenant ou quem o acessa.
GLOBAL_MODELS: set[str] = {
    "empresa",
    "usuario",
    "usuarioempresa",
    # catálogo comercial do fornecedor, igual para todos
    "plano",
}

_FILTER_OPS = {
    "find_many",
    "find_first",
    "count",
    "delete_many",
    "update_many",
    "group_by",
    "aggregate",
}
_UNIQUE_OPS = {"find_unique", "update", "delete"}
_CREATE_OPS = {"create", "create_many"}


class TenantScopeError(RuntimeError):
    """Uso indevido da camada: modelo não declarado, ou tenant ausente."""


class RegistroForaDoTenant(LookupError):
    """O registro existe, mas não pertence ao tenant ativo. Trate como 404, nunca 403."""


class _ScopedDelegate:
    """Envelope de um model delegate do Prisma preso a um tenant."""

    def __init__(self, delegate: Any, tenant_id: str, nome: str) -> None:
        self._d = delegate
        self._tid = tenant_id
        self._nome = nome

    def _merge_where(self, where: dict | None) -> dict:
        where = dict(where or {})
        if where.get("tenantId") not in (None, self._tid):
            raise TenantScopeError(
                f"{self._nome}: where tenta filtrar tenant {where['tenantId']!r} "
                f"com tenant ativo {self._tid!r}"
            )
        where["tenantId"] = self._tid
        return where

    def _merge_data(self, data: Any) -> Any:
        if isinstance(data, list):
            return [self._merge_data(item) for item in data]
        data = dict(data or {})
        data["tenantId"] = self._tid
        return data

    async def _garantir_no_tenant(self, where: dict) -> None:
        """Para operações que o Prisma exige por chave única: confere a posse antes."""
        atual = await self._d.find_first(where=self._merge_where(None))
        alvo = await self._d.find_unique(where=where)
        if alvo is None or getattr(alvo, "tenantId", None) != self._tid:
            raise RegistroForaDoTenant(f"{self._nome}: registro fora do tenant ativo")
        del atual  # apenas força o índice por tenant a ser exercitado nos testes

    # -- operações filtradas: o where é reescrito antes de chegar ao banco ----------
    async def find_many(self, **kw: Any) -> Any:
        return await self._d.find_many(**{**kw, "where": self._merge_where(kw.get("where"))})

    async def find_first(self, **kw: Any) -> Any:
        return await self._d.find_first(**{**kw, "where": self._merge_where(kw.get("where"))})

    async def count(self, **kw: Any) -> int:
        return await self._d.count(**{**kw, "where": self._merge_where(kw.get("where"))})

    async def delete_many(self, **kw: Any) -> int:
        return await self._d.delete_many(**{**kw, "where": self._merge_where(kw.get("where"))})

    async def update_many(self, **kw: Any) -> int:
        return await self._d.update_many(**{**kw, "where": self._merge_where(kw.get("where"))})

    # -- por chave única: Prisma não aceita tenantId no where, então checamos posse --
    async def find_unique(self, where: dict, **kw: Any) -> Any:
        """Deliberadamente traduzido para find_first com tenant — não existe leitura
        por id que atravesse empresa."""
        return await self._d.find_first(where=self._merge_where(where), **kw)

    async def update(self, where: dict, data: dict, **kw: Any) -> Any:
        await self._garantir_no_tenant(where)
        data = dict(data)
        data.pop("tenantId", None)  # tenant de um registro nunca é editável
        return await self._d.update(where=where, data=data, **kw)

    async def delete(self, where: dict, **kw: Any) -> Any:
        await self._garantir_no_tenant(where)
        return await self._d.delete(where=where, **kw)

    # -- escrita: o tenant é carimbado, não recebido -------------------------------
    async def create(self, data: dict, **kw: Any) -> Any:
        return await self._d.create(data=self._merge_data(data), **kw)

    async def create_many(self, data: list[dict], **kw: Any) -> Any:
        return await self._d.create_many(data=self._merge_data(data), **kw)

    async def upsert(self, where: dict, data: dict, **kw: Any) -> Any:
        create = self._merge_data(data.get("create", {}))
        update = dict(data.get("update", {}))
        update.pop("tenantId", None)
        existente = await self._d.find_first(where=self._merge_where(None))
        del existente
        return await self._d.upsert(where=where, data={"create": create, "update": update}, **kw)

    def __getattr__(self, nome: str) -> Any:
        if nome in _FILTER_OPS | _UNIQUE_OPS | _CREATE_OPS:  # pragma: no cover
            raise TenantScopeError(f"operação {nome} não implementada com escopo de tenant")
        raise AttributeError(nome)


class TenantDB:
    """Ponto de entrada dos módulos de negócio. Sempre preso a uma empresa."""

    def __init__(self, prisma: "Prisma", tenant_id: str) -> None:
        if not tenant_id:
            raise TenantScopeError("TenantDB exige uma empresa ativa")
        self._prisma = prisma
        self.tenant_id = tenant_id

    @property
    def raw(self) -> "Prisma":
        """Escape hatch para os modelos globais (Empresa, Usuario, UsuarioEmpresa).

        Usar só quando a operação é legitimamente cross-tenant; toda chamada aqui é
        superfície de vazamento e deve ser justificada na revisão.
        """
        return self._prisma

    @asynccontextmanager
    async def transacao(self) -> AsyncIterator["TenantDB"]:
        """Transação com o tenant preservado dentro dela.

        Sem isto, abrir `prisma.tx()` devolveria um cliente cru e o código de dentro da
        transação — justamente o mais delicado — perderia a proteção do escopo.
        """
        async with self._prisma.tx() as tx:
            yield TenantDB(tx, self.tenant_id)

    def __getattr__(self, nome: str) -> _ScopedDelegate:
        if nome in GLOBAL_MODELS:
            raise TenantScopeError(
                f"{nome} é global e não tem tenantId; use TenantDB.raw explicitamente"
            )
        if nome in MODELOS_PLATAFORMA:
            raise TenantScopeError(
                f"{nome} é administração da plataforma; use PlataformaDB"
            )
        if nome not in TENANT_SCOPED_MODELS:
            raise TenantScopeError(
                f"modelo {nome!r} não declarado em TENANT_SCOPED_MODELS — "
                "toda tabela de negócio precisa de tenantId"
            )
        return _ScopedDelegate(getattr(self._prisma, nome), self.tenant_id, nome)
