import { describe, expect, it } from 'vitest';
import { BRAND_PADRAO, applyBrand, brandValido } from '../applyBrand';

describe('brandValido', () => {
  it('aceita hex de 3 e de 6 dígitos', () => {
    expect(brandValido({ accent: '#abc', accentSoft: '#AABBCC', onAccent: '#fff' })).toEqual({
      accent: '#abc',
      accentSoft: '#AABBCC',
      onAccent: '#fff',
    });
  });

  it('cai no padrão quando o valor não é hex', () => {
    // Um valor livre vindo do banco viraria injeção de CSS na raiz do documento.
    expect(brandValido({ accent: 'red; background: url(x)' }).accent).toBe(BRAND_PADRAO.accent);
    expect(brandValido(null)).toEqual(BRAND_PADRAO);
  });
});

describe('applyBrand', () => {
  it('escreve as três custom properties e nada mais', () => {
    const root = document.createElement('div');
    applyBrand({ accent: '#7a2ff2', accentSoft: '#f1e8fe', onAccent: '#ffffff' }, root);

    expect(root.style.getPropertyValue('--brand-accent')).toBe('#7a2ff2');
    expect(root.style.getPropertyValue('--brand-accent-soft')).toBe('#f1e8fe');
    expect(root.style.getPropertyValue('--brand-on-accent')).toBe('#ffffff');
    expect(root.style.length).toBe(3);
  });

  it('trocar de empresa sobrescreve o tema anterior por inteiro', () => {
    const root = document.createElement('div');
    applyBrand({ accent: '#7a2ff2', accentSoft: '#f1e8fe', onAccent: '#ffffff' }, root);
    applyBrand({ accent: '#0b7077', accentSoft: '#e3f0f0', onAccent: '#ffffff' }, root);
    expect(root.style.getPropertyValue('--brand-accent')).toBe('#0b7077');
  });

  it('cor semântica nunca é tocada pela marca', () => {
    const root = document.createElement('div');
    applyBrand({ accent: '#1f7a4d', accentSoft: '#e6f2eb', onAccent: '#ffffff' }, root);
    // Accent verde não transforma --success em "cor da marca": ela nem é escrita aqui.
    expect(root.style.getPropertyValue('--success')).toBe('');
  });
});
