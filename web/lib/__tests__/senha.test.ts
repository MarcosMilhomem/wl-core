import { describe, expect, it } from 'vitest';
import { validarTrocaSenha } from '../senha';

describe('validarTrocaSenha', () => {
  it('aceita uma troca válida', () => {
    expect(validarTrocaSenha('antiga123', 'nova12345', 'nova12345')).toEqual([]);
  });

  it('recusa nova senha curta', () => {
    const erros = validarTrocaSenha('antiga123', '1234567', '1234567');
    expect(erros.map((e) => e.campo)).toContain('nova');
  });

  it('recusa nova senha igual à atual', () => {
    const erros = validarTrocaSenha('mesma1234', 'mesma1234', 'mesma1234');
    expect(erros.map((e) => e.campo)).toContain('nova');
  });

  it('recusa confirmação que não bate', () => {
    const erros = validarTrocaSenha('antiga123', 'nova12345', 'outra6789');
    expect(erros.map((e) => e.campo)).toContain('confirmacao');
  });

  it('não acusa confirmação vazia como erro isolado antes de digitar', () => {
    // Campo ainda não preenchido não deve gerar "não bate" prematuramente.
    const erros = validarTrocaSenha('antiga123', 'nova12345', '');
    expect(erros.map((e) => e.campo)).not.toContain('confirmacao');
  });

  it('acumula mais de um problema ao mesmo tempo', () => {
    const erros = validarTrocaSenha('curta123', 'curta123', 'diferente');
    expect(erros.length).toBeGreaterThan(1);
  });
});
