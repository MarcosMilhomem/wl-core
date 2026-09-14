/**
 * Os quatro valores que mudam por empresa viram três CSS custom properties na raiz.
 * Nada além disto muda entre clientes — o resto é token fixo em tokens.css.
 */
export type Brand = {
  accent: string;
  accentSoft: string;
  onAccent: string;
};

export const BRAND_PADRAO: Brand = {
  accent: '#0b7077',
  accentSoft: '#e3f0f0',
  onAccent: '#ffffff',
};

/** Aceita só hex — um valor arbitrário aqui seria injeção de CSS via banco. */
const HEX = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;

export function brandValido(brand: Partial<Brand> | null | undefined): Brand {
  const seguro = (v: unknown, padrao: string) =>
    typeof v === 'string' && HEX.test(v) ? v : padrao;
  return {
    accent: seguro(brand?.accent, BRAND_PADRAO.accent),
    accentSoft: seguro(brand?.accentSoft, BRAND_PADRAO.accentSoft),
    onAccent: seguro(brand?.onAccent, BRAND_PADRAO.onAccent),
  };
}

export function applyBrand(brand: Brand, root: HTMLElement = document.documentElement): void {
  const b = brandValido(brand);
  root.style.setProperty('--brand-accent', b.accent);
  root.style.setProperty('--brand-accent-soft', b.accentSoft);
  root.style.setProperty('--brand-on-accent', b.onAccent);
}
