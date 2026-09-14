/**
 * Caminho SVG suave, monotônico (Fritsch–Carlson → Bézier cúbica), para o painel de
 * saldo do gráfico de tendência.
 *
 * Ligar ponto a ponto com reta (`M L L L`) é fiel ao dado mas lê como traçado de caixa
 * registradora. A primeira versão suavizava com Catmull-Rom simples — e um mês real
 * revelou o problema: um único lançamento no meio de dias zerados (zero, zero, pico,
 * zero, zero) fazia a curva ultrapassar (overshoot) o valor real antes e depois do
 * pico, mergulhando abaixo de zero como se o saldo tivesse ficado negativo, o que
 * nunca aconteceu. Isso não é estética — é a curva inventando um valor que o dado não
 * tem.
 *
 * Interpolação monotônica (Fritsch–Carlson, a mesma técnica do `curveMonotoneX` do
 * D3) resolve isso por construção: a curva entre dois pontos nunca sai do intervalo
 * `[mín(y0, y1), máx(y0, y1)]` deles. Suaviza a forma como o olho liga um dia ao
 * outro; nunca suaviza — nem inventa — o valor.
 */

export type PontoXY = { x: number; y: number };

function fmt(n: number): string {
  return n.toFixed(1);
}

/** Sinal, tratando zero como "sem direção" — usado para zerar a tangente num vale ou
 * pico exato, onde qualquer inclinação criaria overshoot. */
function mesmoSinal(a: number, b: number): boolean {
  return a > 0 === b > 0;
}

export function curvaMonotona(pontos: readonly PontoXY[]): string {
  const n = pontos.length;
  if (n === 0) return '';
  if (n === 1) return `M ${fmt(pontos[0].x)} ${fmt(pontos[0].y)}`;

  const xs = pontos.map((p) => p.x);
  const ys = pontos.map((p) => p.y);

  // Inclinação (secante) de cada segmento entre dias consecutivos.
  const d: number[] = [];
  for (let i = 0; i < n - 1; i++) {
    const dx = xs[i + 1] - xs[i];
    d.push(dx === 0 ? 0 : (ys[i + 1] - ys[i]) / dx);
  }

  // Tangente inicial em cada ponto: média das duas secantes vizinhas — mas zerada
  // quando elas trocam de sinal (um vale ou pico local). É essa tangente zerada que
  // impede a curva de "continuar descendo" depois de um vale e ultrapassá-lo.
  const m: number[] = new Array(n);
  m[0] = d[0] ?? 0;
  m[n - 1] = d[n - 2] ?? 0;
  for (let i = 1; i < n - 1; i++) {
    const antes = d[i - 1];
    const depois = d[i];
    m[i] = antes === 0 || depois === 0 || !mesmoSinal(antes, depois) ? 0 : (antes + depois) / 2;
  }

  // Restrição de Fritsch–Carlson: reescala a tangente quando ela mandaria a curva
  // passar do valor de um dos dois pontos do segmento — o overshoot que causava o
  // "saldo negativo fantasma".
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) {
      m[i] = 0;
      m[i + 1] = 0;
      continue;
    }
    const alpha = m[i] / d[i];
    const beta = m[i + 1] / d[i];
    const soma = alpha * alpha + beta * beta;
    if (soma > 9) {
      const tau = 3 / Math.sqrt(soma);
      m[i] = tau * alpha * d[i];
      m[i + 1] = tau * beta * d[i];
    }
  }

  const partes = [`M ${fmt(xs[0])} ${fmt(ys[0])}`];
  for (let i = 0; i < n - 1; i++) {
    const dx = xs[i + 1] - xs[i];
    const cp1x = xs[i] + dx / 3;
    const cp1y = ys[i] + (m[i] * dx) / 3;
    const cp2x = xs[i + 1] - dx / 3;
    const cp2y = ys[i + 1] - (m[i + 1] * dx) / 3;
    partes.push(
      `C ${fmt(cp1x)} ${fmt(cp1y)} ${fmt(cp2x)} ${fmt(cp2y)} ${fmt(xs[i + 1])} ${fmt(ys[i + 1])}`,
    );
  }
  return partes.join(' ');
}

/** A mesma curva, fechada até uma linha de base — o preenchimento em degradê sob a
 * linha de saldo. `baseY` é a coordenada Y do zero (ou do fundo do painel). */
export function areaSuave(pontos: readonly PontoXY[], baseY: number): string {
  if (pontos.length === 0) return '';
  const linha = curvaMonotona(pontos);
  const primeiro = pontos[0];
  const ultimo = pontos[pontos.length - 1];
  return `${linha} L ${fmt(ultimo.x)} ${fmt(baseY)} L ${fmt(primeiro.x)} ${fmt(baseY)} Z`;
}
