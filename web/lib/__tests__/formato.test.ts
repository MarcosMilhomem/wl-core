import { describe, expect, it } from 'vitest';
import { brl, dataBr, hojeIso, iniciais, mesAtual, quantidade } from '../formato';

describe('brl', () => {
  it('usa o formato do design system: separador de milhar sempre', () => {
    // ` ` é o espaço não separável que o Intl usa depois de R$.
    expect(brl(1240).replace(/ /g, ' ')).toBe('R$ 1.240,00');
    expect(brl('36.00').replace(/ /g, ' ')).toBe('R$ 36,00');
    expect(brl(1234567.89).replace(/ /g, ' ')).toBe('R$ 1.234.567,89');
  });

  it('não quebra com entrada inválida', () => {
    expect(brl('abc')).toBe('R$ 0,00');
  });
});

describe('quantidade', () => {
  it('inteiro sai sem casas, fracionado mantém até três', () => {
    expect(quantidade(3)).toBe('3');
    expect(quantidade('10')).toBe('10');
    expect(quantidade(0.35)).toBe('0,35');
  });
});

describe('dataBr', () => {
  it('formata ISO em dd/mm/aaaa', () => {
    expect(dataBr('2026-03-15T00:00:00Z')).toBe('15/03/2026');
  });

  it('vazio e inválido viram travessão', () => {
    expect(dataBr(null)).toBe('—');
    expect(dataBr('não é data')).toBe('—');
  });
});

describe('iniciais', () => {
  it('pega primeira e última palavra', () => {
    expect(iniciais('Espetaria do Zé')).toBe('EZ');
    expect(iniciais('Oficina Central')).toBe('OC');
  });

  it('nome único usa as duas primeiras letras', () => {
    expect(iniciais('Padaria')).toBe('PA');
  });

  it('vazio não quebra', () => {
    expect(iniciais('   ')).toBe('?');
  });
});

describe('mesAtual', () => {
  it('devolve o primeiro e o último dia do mês', () => {
    expect(mesAtual(new Date('2026-02-17T12:00:00Z'))).toEqual({
      inicio: '2026-02-01',
      fim: '2026-02-28',
    });
  });

  it('acerta o fim de mês de 31 dias e o bissexto', () => {
    expect(mesAtual(new Date('2026-01-10T12:00:00Z')).fim).toBe('2026-01-31');
    expect(mesAtual(new Date('2028-02-10T12:00:00Z')).fim).toBe('2028-02-29');
  });
});

describe('hojeIso', () => {
  it('usa o fuso local, não UTC', () => {
    // O caso que motivou a função: 21h em Brasília (UTC-3) já é o dia seguinte em
    // UTC, e `toISOString().slice(0,10)` faria o lançamento nascer com a data de
    // amanhã. Aqui a data é montada a partir dos getters locais.
    const noite = new Date(2026, 8, 13, 21, 30);
    expect(hojeIso(noite)).toBe('2026-09-13');
  });

  it('preenche mês e dia com zero à esquerda', () => {
    expect(hojeIso(new Date(2026, 0, 5))).toBe('2026-01-05');
  });
});
