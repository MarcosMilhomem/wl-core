"""Relógio injetável.

Recorrência é uma regra sobre o tempo, e regra sobre o tempo que lê `datetime.now()`
direto não tem como ser testada — só esperando o mês virar. Todo código de domínio que
precisa saber "que dia é hoje" pergunta aqui.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timezone
from typing import Iterator

_congelado: datetime | None = None


def agora() -> datetime:
    return _congelado if _congelado is not None else datetime.now(timezone.utc)


def hoje() -> date:
    return agora().date()


@contextmanager
def congelado_em(momento: datetime | str) -> Iterator[datetime]:
    """Congela o relógio num instante. Só para testes.

    >>> with congelado_em("2026-02-05"):
    ...     hoje()
    datetime.date(2026, 2, 5)
    """
    global _congelado
    if isinstance(momento, str):
        momento = datetime.fromisoformat(momento)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)

    anterior = _congelado
    _congelado = momento
    try:
        yield momento
    finally:
        _congelado = anterior
