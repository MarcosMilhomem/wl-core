"""Aritmética de recorrência — sem banco, sem I/O, só datas.

Separada do serviço de propósito: a parte que erra em recorrência é o cálculo de data
(mês de 31 dias, ano bissexto, virada de ano), e isso merece ser testado sozinho.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from enum import Enum


class Frequencia(str, Enum):
    SEMANAL = "SEMANAL"
    QUINZENAL = "QUINZENAL"
    MENSAL = "MENSAL"
    ANUAL = "ANUAL"


def _dia_valido(ano: int, mes: int, dia: int) -> int:
    """Encaixa o dia âncora no mês: 31 em fevereiro vira 28 (ou 29)."""
    return min(dia, calendar.monthrange(ano, mes)[1])


def proxima_data(atual: date, frequencia: Frequencia, dia_ancora: int | None = None) -> date:
    """Data da próxima ocorrência depois de `atual`.

    `dia_ancora` é o dia do mês do lançamento original. Sem ele, um aluguel do dia 31
    escorregaria para sempre: 31/jan geraria 28/fev, depois 28/mar, depois 28/abr.
    Com ele, fevereiro é a exceção e março volta ao 31.
    """
    if frequencia is Frequencia.SEMANAL:
        return atual + timedelta(days=7)
    if frequencia is Frequencia.QUINZENAL:
        return atual + timedelta(days=14)

    ancora = dia_ancora or atual.day

    if frequencia is Frequencia.ANUAL:
        ano = atual.year + 1
        # 29/fev de ano bissexto cai em 28/fev nos anos comuns.
        return date(ano, atual.month, _dia_valido(ano, atual.month, ancora))

    # MENSAL
    ano, mes = (atual.year + 1, 1) if atual.month == 12 else (atual.year, atual.month + 1)
    return date(ano, mes, _dia_valido(ano, mes, ancora))


def ocorrencias_ate(
    inicio: date,
    frequencia: Frequencia,
    ate: date,
    dia_ancora: int | None = None,
    limite: date | None = None,
) -> list[date]:
    """Todas as datas de `inicio` (inclusive) até `ate`, respeitando o fim da recorrência.

    Devolve lista vazia quando não há nada a materializar — o caso mais comum, já que
    o job roda todo dia e a maioria dos dias não é dia de aluguel.
    """
    datas: list[date] = []
    atual = inicio
    while atual <= ate and (limite is None or atual <= limite):
        datas.append(atual)
        atual = proxima_data(atual, frequencia, dia_ancora)
    return datas
