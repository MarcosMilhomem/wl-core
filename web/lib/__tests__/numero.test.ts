import { describe, expect, it } from 'vitest';
import {
  centavosParaTextoBr,
  filtrarInteiro,
  formatarMoedaAoSair,
  formatarQuantidadeAoSair,
  moedaParaApi,
  quantidadeParaApi,
} from '../numero';

describe('centavosParaTextoBr', () => {
  it('formata com vírgula decimal e ponto de milhar', () => {
    expect(centavosParaTextoBr(0)).toBe('0,00');
    expect(centavosParaTextoBr(1234)).toBe('12,34');
    expect(centavosParaTextoBr(1_234_567)).toBe('12.345,67');
  });

  it('preserva o sinal negativo', () => {
    expect(centavosParaTextoBr(-1234)).toBe('-12,34');
  });
});

describe('formatarMoedaAoSair', () => {
  it('aceita vírgula ou ponto e sempre devolve o formato do design system', () => {
    expect(formatarMoedaAoSair('12,5')).toBe('12,50');
    expect(formatarMoedaAoSair('12.5')).toBe('12,50');
    expect(formatarMoedaAoSair('1234')).toBe('1.234,00');
    expect(formatarMoedaAoSair('1234,5')).toBe('1.234,50');
  });

  it('campo vazio continua vazio — quem cobra é a validação, não a máscara', () => {
    expect(formatarMoedaAoSair('')).toBe('');
    expect(formatarMoedaAoSair('   ')).toBe('');
  });
});

describe('moedaParaApi', () => {
  it('sempre entrega ponto decimal, o que o Decimal do backend espera', () => {
    // O bug que isto evita: "12,34" mandado direto pro backend quebraria o Decimal do
    // Pydantic — vírgula não é separador decimal válido em Python.
    expect(moedaParaApi('12,34')).toBe('12.34');
    expect(moedaParaApi('1.234,56')).toBe('1234.56');
    expect(moedaParaApi('12.34')).toBe('12.34');
  });

  it('sobrevive ao round-trip: digitar, sair do campo (reformata), depois enviar', () => {
    const digitado = '1234,5';
    const reformatado = formatarMoedaAoSair(digitado); // "1.234,50"
    expect(moedaParaApi(reformatado)).toBe('1234.50');
  });
});

describe('formatarQuantidadeAoSair', () => {
  it('inteiro sai sem casas — mesma convenção de lib/formato.ts::quantidade', () => {
    expect(formatarQuantidadeAoSair('1200')).toBe('1200');
    expect(formatarQuantidadeAoSair('5')).toBe('5');
  });

  it('fracionado mantém as casas, com vírgula', () => {
    expect(formatarQuantidadeAoSair('0.35')).toBe('0,35');
    expect(formatarQuantidadeAoSair('0,35')).toBe('0,35');
  });

  it('vazio continua vazio', () => {
    expect(formatarQuantidadeAoSair('')).toBe('');
  });
});

describe('quantidadeParaApi', () => {
  it('converte vírgula para ponto', () => {
    expect(quantidadeParaApi('0,350')).toBe('0.35');
  });

  it('vazio ou inválido vira zero', () => {
    expect(quantidadeParaApi('')).toBe('0');
    expect(quantidadeParaApi('abc')).toBe('0');
  });

  it('sobrevive ao round-trip de uma quantidade grande já formatada com milhar', () => {
    // formatarQuantidadeAoSair('1234.5') produz "1.234,5" (ponto de milhar); mandar
    // isso de volta pro parser sem tirar o ponto daria "1.234.5" e viraria NaN.
    expect(quantidadeParaApi(formatarQuantidadeAoSair('1234.5'))).toBe('1234.5');
  });
});

describe('filtrarInteiro', () => {
  it('remove tudo que não é dígito', () => {
    expect(filtrarInteiro('1a2b3')).toBe('123');
    expect(filtrarInteiro('12,5')).toBe('125');
    expect(filtrarInteiro('')).toBe('');
  });
});
