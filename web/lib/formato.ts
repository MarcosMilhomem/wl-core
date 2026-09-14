/**
 * Formatação de exibição. O design system é explícito sobre moeda:
 * `R$ 1.240,00`, sempre com separador de milhar, sempre em mono 600.
 */

export function brl(valor: number | string): string {
  const numero = typeof valor === 'string' ? Number(valor) : valor;
  if (!Number.isFinite(numero)) return 'R$ 0,00';
  return numero.toLocaleString('pt-BR', {
    style: 'currency',
    currency: 'BRL',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/** Quantidade sem casas quando inteira; até três quando fracionada (0,350 kg). */
export function quantidade(valor: number | string): string {
  const numero = typeof valor === 'string' ? Number(valor) : valor;
  if (!Number.isFinite(numero)) return '0';
  return Number.isInteger(numero)
    ? String(numero)
    : numero.toLocaleString('pt-BR', { maximumFractionDigits: 3 });
}

export function dataBr(valor: string | Date | null | undefined): string {
  if (!valor) return '—';
  const data = typeof valor === 'string' ? new Date(valor) : valor;
  if (Number.isNaN(data.getTime())) return '—';
  return data.toLocaleDateString('pt-BR', { timeZone: 'UTC' });
}

/** Iniciais para a marca quando a empresa ainda não subiu logo. */
export function iniciais(nome: string): string {
  const partes = nome.split(/\s+/).filter(Boolean);
  if (partes.length === 0) return '?';
  if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
  return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
}

/** Hoje no formato que o <input type="date"> e a API esperam (YYYY-MM-DD). */
export function hojeIso(hoje = new Date()): string {
  // Fuso local, não UTC: às 21h de Brasília o `toISOString` já virou o dia seguinte,
  // e o lançamento nasceria com a data de amanhã.
  const mes = String(hoje.getMonth() + 1).padStart(2, '0');
  const dia = String(hoje.getDate()).padStart(2, '0');
  return `${hoje.getFullYear()}-${mes}-${dia}`;
}

/** Primeiro e último dia do mês, no formato que a API espera. */
export function mesAtual(hoje = new Date()): { inicio: string; fim: string } {
  const ano = hoje.getFullYear();
  const mes = hoje.getMonth();
  const iso = (d: Date) => d.toISOString().slice(0, 10);
  return { inicio: iso(new Date(Date.UTC(ano, mes, 1))), fim: iso(new Date(Date.UTC(ano, mes + 1, 0))) };
}
