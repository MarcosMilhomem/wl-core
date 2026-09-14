"""Ciclo de vida da conexão Prisma. Um cliente por processo."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from prisma import Prisma

_prisma: Prisma | None = None


def get_prisma() -> Prisma:
    if _prisma is None:
        raise RuntimeError("Prisma não conectado; use o lifespan da aplicação")
    return _prisma


def set_prisma(cliente: Prisma | None) -> None:
    """Ponto de injeção para os testes trocarem o cliente."""
    global _prisma
    _prisma = cliente


@asynccontextmanager
async def conexao() -> AsyncIterator[Prisma]:
    cliente = Prisma()
    await cliente.connect()
    set_prisma(cliente)
    try:
        yield cliente
    finally:
        set_prisma(None)
        await cliente.disconnect()
