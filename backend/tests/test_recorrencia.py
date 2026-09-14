"""Aritmética de recorrência — sem banco, só datas.

O que erra em recorrência é o calendário: mês de 31 dias, fevereiro, ano bissexto,
virada de ano. Por isso este arquivo testa o cálculo sozinho, antes de qualquer I/O.
"""
from datetime import date

from app.modules.financeiro.recorrencia import Frequencia, ocorrencias_ate, proxima_data


def test_mensal_simples():
    assert proxima_data(date(2026, 1, 5), Frequencia.MENSAL) == date(2026, 2, 5)


def test_mensal_vira_o_ano():
    assert proxima_data(date(2026, 12, 10), Frequencia.MENSAL) == date(2027, 1, 10)


def test_dia_31_encolhe_em_fevereiro_e_volta_depois():
    """O escorregamento clássico: sem âncora, 31/jan viraria 28 para sempre."""
    jan = date(2026, 1, 31)
    fev = proxima_data(jan, Frequencia.MENSAL, dia_ancora=31)
    assert fev == date(2026, 2, 28)

    mar = proxima_data(fev, Frequencia.MENSAL, dia_ancora=31)
    assert mar == date(2026, 3, 31)  # voltou ao 31, não ficou preso no 28

    abr = proxima_data(mar, Frequencia.MENSAL, dia_ancora=31)
    assert abr == date(2026, 4, 30)


def test_dia_29_em_fevereiro_bissexto():
    assert proxima_data(date(2028, 1, 29), Frequencia.MENSAL, dia_ancora=29) == date(2028, 2, 29)
    assert proxima_data(date(2026, 1, 29), Frequencia.MENSAL, dia_ancora=29) == date(2026, 2, 28)


def test_anual_de_29_de_fevereiro_cai_em_28():
    assert proxima_data(date(2028, 2, 29), Frequencia.ANUAL, dia_ancora=29) == date(2029, 2, 28)


def test_semanal_e_quinzenal():
    assert proxima_data(date(2026, 1, 5), Frequencia.SEMANAL) == date(2026, 1, 12)
    assert proxima_data(date(2026, 1, 5), Frequencia.QUINZENAL) == date(2026, 1, 19)


def test_ocorrencias_ate_lista_o_periodo_inteiro():
    datas = ocorrencias_ate(date(2026, 2, 5), Frequencia.MENSAL, ate=date(2026, 5, 1), dia_ancora=5)
    assert datas == [date(2026, 2, 5), date(2026, 3, 5), date(2026, 4, 5)]


def test_ocorrencias_ate_vazio_quando_ainda_nao_venceu():
    # O caso mais comum: o job roda todo dia, e quase todo dia não é dia de aluguel.
    assert ocorrencias_ate(date(2026, 3, 5), Frequencia.MENSAL, ate=date(2026, 2, 20)) == []


def test_ocorrencias_respeitam_o_fim_da_recorrencia():
    datas = ocorrencias_ate(
        date(2026, 2, 5),
        Frequencia.MENSAL,
        ate=date(2026, 12, 1),
        dia_ancora=5,
        limite=date(2026, 4, 5),
    )
    assert datas == [date(2026, 2, 5), date(2026, 3, 5), date(2026, 4, 5)]
