import { describe, expect, it } from 'vitest';
import {
  type CamposLancamento,
  camposVazios,
  montarPayloadLancamento,
  validarLancamento,
} from '../lancamento';

const base: CamposLancamento = { ...camposVazios('2026-09-13'), descricao: 'Aluguel', valor: '1.800,00' };

describe('validarLancamento', () => {
  it('exige descrição', () => {
    expect(validarLancamento({ ...base, descricao: '  ' }).map((p) => p.campo)).toContain(
      'descricao',
    );
  });

  it('recusa valor zerado antes de gastar uma ida ao backend', () => {
    expect(validarLancamento({ ...base, valor: '0,00' }).map((p) => p.campo)).toContain('valor');
    expect(validarLancamento({ ...base, valor: '' }).map((p) => p.campo)).toContain('valor');
  });

  it('fim de repetição sem frequência não quer dizer nada', () => {
    const c = { ...base, recorrenciaAte: '2026-12-31' };
    expect(validarLancamento(c).map((p) => p.campo)).toContain('recorrenciaAte');
  });

  it('repetição não pode terminar antes de começar', () => {
    const c: CamposLancamento = {
      ...base,
      frequencia: 'MENSAL',
      data: '2026-09-13',
      recorrenciaAte: '2026-01-01',
    };
    expect(validarLancamento(c).map((p) => p.campo)).toContain('recorrenciaAte');
  });

  it('passa no caso comum', () => {
    expect(validarLancamento(base)).toEqual([]);
    expect(validarLancamento({ ...base, frequencia: 'MENSAL', recorrenciaAte: '2027-09-13' })).toEqual(
      [],
    );
  });
});

describe('montarPayloadLancamento', () => {
  it('converte a vírgula que todo mundo digita para o ponto que o Decimal exige', () => {
    expect((montarPayloadLancamento(base) as any).valor).toBe('1800.00');
  });

  it('categoria e frequência vazias viram null, não string vazia', () => {
    const p = montarPayloadLancamento(base) as any;
    expect(p.categoria_id).toBeNull();
    expect(p.frequencia).toBeNull();
    expect(p.recorrencia_ate).toBeNull();
  });

  it('leva a recorrência quando escolhida', () => {
    const p = montarPayloadLancamento({
      ...base,
      frequencia: 'MENSAL',
      recorrenciaAte: '2027-09-13',
      categoriaId: 'cat-1',
    }) as any;
    expect(p.frequencia).toBe('MENSAL');
    expect(p.recorrencia_ate).toBe('2027-09-13');
    expect(p.categoria_id).toBe('cat-1');
  });

  it('despesa é o padrão — é o que falta lançar à mão; receita já vem da venda', () => {
    expect(camposVazios('2026-09-13').tipo).toBe('DESPESA');
    expect((montarPayloadLancamento(base) as any).tipo).toBe('DESPESA');
  });

  it('descrição sai sem espaço sobrando nas pontas', () => {
    expect((montarPayloadLancamento({ ...base, descricao: '  Energia  ' }) as any).descricao).toBe(
      'Energia',
    );
  });
});
