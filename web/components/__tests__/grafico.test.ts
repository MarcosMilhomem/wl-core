import { describe, expect, it } from 'vitest';
import { type LinhaCategoria, corSegura, proporcoes } from '../GraficoCategorias';

const linha = (nome: string, total: string, cor: string): LinhaCategoria => ({
  categoria_id: nome,
  categoria_nome: nome,
  cor,
  tipo: 'DESPESA',
  total,
  quantidade: 1,
});

describe('corSegura', () => {
  it('aceita hex de 3 e 6 dígitos', () => {
    expect(corSegura('#b4372c')).toBe('#b4372c');
    expect(corSegura('#abc')).toBe('#abc');
  });

  it('recusa valor livre — seria injeção de estilo vinda do banco', () => {
    expect(corSegura('red; background: url(x)')).toBe('var(--text-disabled)');
    expect(corSegura(null)).toBe('var(--text-disabled)');
    expect(corSegura('')).toBe('var(--text-disabled)');
  });
});

describe('proporcoes', () => {
  it('a maior barra ocupa 100% e as outras são relativas a ela', () => {
    const larguras = proporcoes([
      linha('Vendas', '1000.00', '#1f7a4d'),
      linha('Insumos', '250.00', '#b4372c'),
    ]);
    expect(larguras).toEqual([100, 25]);
  });

  it('tudo zerado não divide por zero', () => {
    expect(proporcoes([linha('X', '0', '#000'), linha('Y', '0', '#111')])).toEqual([0, 0]);
  });

  it('lista vazia devolve lista vazia', () => {
    expect(proporcoes([])).toEqual([]);
  });

  it('usa o módulo do valor', () => {
    expect(proporcoes([linha('A', '-100', '#000'), linha('B', '50', '#111')])).toEqual([100, 50]);
  });
});
