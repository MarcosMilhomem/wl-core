/**
 * Série diária para o gráfico de tendência da Início.
 *
 * Agrega lançamentos do período em um ponto por dia. De propósito, não tenta
 * reconstruir "a receber"/"a pagar" ao longo do tempo: `pago` é um estado de agora
 * (o backend não guarda `pagoEm`), então um dia do passado não tem como saber se algo
 * já estava quitado naquele momento — mostrar isso como série histórica seria inventar
 * dado. O que entra aqui nasce datado de verdade: receita, despesa, e os dois saldos
 * derivados deles (ver docs/design-system.md > Gráfico de linha).
 */

export type LancamentoParaSerie = {
  data: string;
  valor: string | number;
  tipo: 'RECEITA' | 'DESPESA';
};

export type PontoSerie = {
  /** YYYY-MM-DD. O backend grava a data do lançamento à meia-noite UTC — os 10
   * primeiros caracteres do ISO já são o dia certo, sem risco de fuso empurrar a data
   * (mesma convenção de `lib/formato.ts::dataBr`, que lê em UTC pelo mesmo motivo). */
  data: string;
  receitas: number;
  despesas: number;
  saldoDia: number;
  saldoAcumulado: number;
};

export const METRICAS = ['receitas', 'despesas', 'saldoDia', 'saldoAcumulado'] as const;
export type Metrica = (typeof METRICAS)[number];

function chaveDia(iso: string): string {
  return iso.slice(0, 10);
}

/** Todo dia entre `inicio` e `fim` (inclusive), mesmo sem lançamento — pra linha não
 * pular direto de um ponto a outro como se os dias vazios não tivessem existido. */
export function diasDoPeriodo(inicio: string, fim: string): string[] {
  if (!inicio || !fim || inicio > fim) return [];
  const dias: string[] = [];
  let atual = new Date(`${inicio}T00:00:00Z`).getTime();
  const ultimo = new Date(`${fim}T00:00:00Z`).getTime();
  const UM_DIA = 86_400_000;
  for (; atual <= ultimo; atual += UM_DIA) {
    dias.push(new Date(atual).toISOString().slice(0, 10));
  }
  return dias;
}

export function calcularSerie(
  lancamentos: LancamentoParaSerie[],
  inicio: string,
  fim: string,
): PontoSerie[] {
  const porDia = new Map<string, { receitas: number; despesas: number }>();
  for (const l of lancamentos) {
    const dia = chaveDia(l.data);
    const linha = porDia.get(dia) ?? { receitas: 0, despesas: 0 };
    const valor = Number(l.valor) || 0;
    if (l.tipo === 'RECEITA') linha.receitas += valor;
    else linha.despesas += valor;
    porDia.set(dia, linha);
  }

  let acumulado = 0;
  return diasDoPeriodo(inicio, fim).map((dia) => {
    const { receitas, despesas } = porDia.get(dia) ?? { receitas: 0, despesas: 0 };
    const saldoDia = receitas - despesas;
    acumulado += saldoDia;
    return { data: dia, receitas, despesas, saldoDia, saldoAcumulado: acumulado };
  });
}

/** Escala linear de um conjunto de valores para coordenada Y de SVG (0 no topo). O
 * eixo sempre inclui o zero — senão uma série só-positiva pareceria oscilar do nada. */
export function escalaY(valores: number[], altura: number) {
  const min = Math.min(0, ...valores);
  const max = Math.max(0, ...valores, 1); // max=0 quebraria a divisão a seguir
  const amplitude = max - min || 1;
  return {
    min,
    max,
    y: (v: number) => altura - ((v - min) / amplitude) * altura,
  };
}

/** Quais índices de `diasDoPeriodo` viram marcação no eixo X — no máximo `maxTicks`,
 * sempre incluindo o primeiro e o último dia, espaçados o quanto der por igual. Um
 * ponto por dia num mês de 30 dias seria ilegível. */
export function indicesDeTicks(total: number, maxTicks = 6): number[] {
  if (total <= 0) return [];
  if (total <= maxTicks) return Array.from({ length: total }, (_, i) => i);
  const passo = (total - 1) / (maxTicks - 1);
  const indices = Array.from({ length: maxTicks }, (_, i) => Math.round(i * passo));
  return [...new Set(indices)];
}
