import { describe, expect, it } from 'vitest';
import {
  type LancamentoParaSerie,
  calcularSerie,
  diasDoPeriodo,
  escalaY,
  indicesDeTicks,
} from '../serieFinanceira';

describe('diasDoPeriodo', () => {
  it('lista todo dia entre início e fim, inclusive', () => {
    expect(diasDoPeriodo('2026-09-01', '2026-09-04')).toEqual([
      '2026-09-01',
      '2026-09-02',
      '2026-09-03',
      '2026-09-04',
    ]);
  });

  it('um único dia devolve uma lista de um', () => {
    expect(diasDoPeriodo('2026-09-01', '2026-09-01')).toEqual(['2026-09-01']);
  });

  it('atravessa virada de mês sem pular nem duplicar', () => {
    expect(diasDoPeriodo('2026-01-30', '2026-02-02')).toEqual([
      '2026-01-30',
      '2026-01-31',
      '2026-02-01',
      '2026-02-02',
    ]);
  });

  it('fim antes do início devolve lista vazia, não um período invertido', () => {
    expect(diasDoPeriodo('2026-09-10', '2026-09-01')).toEqual([]);
  });
});

describe('calcularSerie', () => {
  const l = (data: string, valor: string, tipo: 'RECEITA' | 'DESPESA'): LancamentoParaSerie => ({
    data,
    valor,
    tipo,
  });

  it('dia sem lançamento vira ponto zerado, não um buraco na linha', () => {
    const serie = calcularSerie([], '2026-09-01', '2026-09-03');
    expect(serie).toEqual([
      { data: '2026-09-01', receitas: 0, despesas: 0, saldoDia: 0, saldoAcumulado: 0 },
      { data: '2026-09-02', receitas: 0, despesas: 0, saldoDia: 0, saldoAcumulado: 0 },
      { data: '2026-09-03', receitas: 0, despesas: 0, saldoDia: 0, saldoAcumulado: 0 },
    ]);
  });

  it('soma vários lançamentos do mesmo dia e calcula o saldo do dia', () => {
    const serie = calcularSerie(
      [
        l('2026-09-01T00:00:00.000Z', '100.00', 'RECEITA'),
        l('2026-09-01T00:00:00.000Z', '50.00', 'RECEITA'),
        l('2026-09-01T00:00:00.000Z', '30.00', 'DESPESA'),
      ],
      '2026-09-01',
      '2026-09-01',
    );
    expect(serie[0].receitas).toBe(150);
    expect(serie[0].despesas).toBe(30);
    expect(serie[0].saldoDia).toBe(120);
    expect(serie[0].saldoAcumulado).toBe(120);
  });

  it('saldo acumulado carrega de um dia para o outro; saldo do dia não', () => {
    const serie = calcularSerie(
      [
        l('2026-09-01T00:00:00.000Z', '100.00', 'RECEITA'),
        l('2026-09-03T00:00:00.000Z', '40.00', 'DESPESA'),
      ],
      '2026-09-01',
      '2026-09-03',
    );
    // dia 2 não teve nada: saldo do dia zera, mas o acumulado carrega os +100.
    expect(serie[1]).toEqual({
      data: '2026-09-02',
      receitas: 0,
      despesas: 0,
      saldoDia: 0,
      saldoAcumulado: 100,
    });
    expect(serie[2].saldoAcumulado).toBe(60);
  });

  it('lê só os 10 primeiros caracteres da data — mesma convenção de dataBr, sem risco de fuso', () => {
    const serie = calcularSerie(
      [l('2026-09-05T00:00:00.000Z', '10.00', 'RECEITA')],
      '2026-09-05',
      '2026-09-05',
    );
    expect(serie[0].receitas).toBe(10);
  });
});

describe('escalaY', () => {
  it('inclui o zero mesmo quando todos os valores são positivos', () => {
    const { min, max } = escalaY([50, 100], 200);
    expect(min).toBe(0);
    expect(max).toBe(100);
  });

  it('mapeia o mínimo para o fundo e o máximo para o topo', () => {
    const { y } = escalaY([0, 100], 200);
    expect(y(0)).toBe(200);
    expect(y(100)).toBe(0);
    expect(y(50)).toBe(100);
  });

  it('tudo zerado não divide por zero', () => {
    const { y } = escalaY([0, 0], 200);
    expect(Number.isFinite(y(0))).toBe(true);
  });

  it('série negativa: o zero fica no meio, não no fundo', () => {
    const { min, max, y } = escalaY([-50, 80], 200);
    expect(min).toBe(-50);
    expect(max).toBe(80);
    expect(y(0)).toBeCloseTo((80 / 130) * 200, 5);
  });
});

describe('indicesDeTicks', () => {
  it('período curto: uma marcação por dia', () => {
    expect(indicesDeTicks(4)).toEqual([0, 1, 2, 3]);
  });

  it('um mês inteiro não vira 30 marcações', () => {
    const indices = indicesDeTicks(30);
    expect(indices.length).toBeLessThanOrEqual(6);
    expect(indices[0]).toBe(0);
    expect(indices[indices.length - 1]).toBe(29);
  });

  it('sempre inclui o primeiro e o último dia', () => {
    expect(indicesDeTicks(90)[0]).toBe(0);
    expect(indicesDeTicks(90).at(-1)).toBe(89);
  });

  it('período vazio não gera marcação', () => {
    expect(indicesDeTicks(0)).toEqual([]);
  });
});
