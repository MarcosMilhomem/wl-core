import { describe, expect, it } from 'vitest';
import { areaSuave, curvaMonotona } from '../curvaSvg';

/** Avalia uma Bézier cúbica em t ∈ [0,1] — usado pra sondar a curva entre dois nós
 * de controle e provar que ela não ultrapassa o intervalo dos pontos reais. */
function bezier(p0: number, p1: number, p2: number, p3: number, t: number): number {
  const u = 1 - t;
  return u ** 3 * p0 + 3 * u ** 2 * t * p1 + 3 * u * t ** 2 * p2 + t ** 3 * p3;
}

/** Extrai os comandos `C` de um `d` de path (pares x,y de cp1, cp2 e ponto final). */
function comandosC(d: string): number[][] {
  return [...d.matchAll(/C ([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+) ([\d.-]+)/g)].map(
    (m) => m.slice(1).map(Number),
  );
}

describe('curvaMonotona', () => {
  it('lista vazia devolve caminho vazio', () => {
    expect(curvaMonotona([])).toBe('');
  });

  it('um ponto só é um M, sem curva', () => {
    expect(curvaMonotona([{ x: 10, y: 20 }])).toBe('M 10.0 20.0');
  });

  it('começa com M no primeiro ponto e termina exatamente no último', () => {
    const pontos = [
      { x: 0, y: 0 },
      { x: 10, y: 40 },
      { x: 20, y: -15 },
      { x: 30, y: 5 },
    ];
    const d = curvaMonotona(pontos);
    expect(d.startsWith('M 0.0 0.0')).toBe(true);
    expect(d.trim().endsWith('30.0 5.0')).toBe(true);
  });

  it('dois pontos reduzem exatamente à reta entre eles (sem tangente vizinha pra suavizar)', () => {
    const d = curvaMonotona([
      { x: 0, y: 0 },
      { x: 10, y: 50 },
    ]);
    const [cp1x, cp1y, cp2x, cp2y] = comandosC(d)[0];
    // Nos dois extremos a tangente é a própria secante — a Hermite cúbica colapsa
    // numa reta, e os pontos de controle caem sobre ela.
    expect(cp1x).toBeCloseTo(10 / 3, 1);
    expect(cp1y).toBeCloseTo(50 / 3, 1);
    expect(cp2x).toBeCloseTo(20 / 3, 1);
    expect(cp2y).toBeCloseTo(100 / 3, 1);
  });

  it('regressão: zero, zero, pico, zero, zero NÃO mergulha abaixo de zero em nenhum segmento', () => {
    // O caso real que motivou a troca de algoritmo: um único lançamento no meio de
    // um mês de dias zerados. Catmull-Rom simples ultrapassava o zero pros dois
    // lados do pico — aqui isso teria que ser impossível.
    const pontos = [
      { x: 0, y: 0 },
      { x: 10, y: 0 },
      { x: 20, y: 0 },
      { x: 30, y: -100 }, // pico (em SVG, y menor é "mais alto"; aqui simulamos com um valor bem diferente)
      { x: 40, y: 0 },
      { x: 50, y: 0 },
      { x: 60, y: 0 },
    ];
    const d = curvaMonotona(pontos);
    const segmentos = comandosC(d);
    let px = pontos[0].x;
    let py = pontos[0].y;
    for (let i = 0; i < segmentos.length; i++) {
      const [cp1x, cp1y, cp2x, cp2y, ex, ey] = segmentos[i];
      const yMin = Math.min(py, ey);
      const yMax = Math.max(py, ey);
      for (let t = 0; t <= 1; t += 0.05) {
        const y = bezier(py, cp1y, cp2y, ey, t);
        expect(y).toBeGreaterThanOrEqual(yMin - 0.5);
        expect(y).toBeLessThanOrEqual(yMax + 0.5);
      }
      px = ex;
      py = ey;
      void cp1x;
      void px;
    }
  });

  it('regressão: mesmo padrão com valores positivos (dia com receita isolado)', () => {
    const pontos = [
      { x: 0, y: 0 },
      { x: 10, y: 0 },
      { x: 20, y: 200 }, // um dia de venda, sozinho
      { x: 30, y: 0 },
      { x: 40, y: 0 },
    ];
    const d = curvaMonotona(pontos);
    const segmentos = comandosC(d);
    let py = pontos[0].y;
    for (const [, cp1y, , cp2y, , ey] of segmentos) {
      const yMin = Math.min(py, ey);
      const yMax = Math.max(py, ey);
      for (let t = 0; t <= 1; t += 0.05) {
        const y = bezier(py, cp1y, cp2y, ey, t);
        expect(y).toBeGreaterThanOrEqual(yMin - 0.5);
        expect(y).toBeLessThanOrEqual(yMax + 0.5);
      }
      py = ey;
    }
  });
});

describe('areaSuave', () => {
  it('lista vazia devolve caminho vazio', () => {
    expect(areaSuave([], 100)).toBe('');
  });

  it('fecha a curva até a base e volta ao ponto inicial (path fechado com Z)', () => {
    const pontos = [
      { x: 0, y: 20 },
      { x: 10, y: 5 },
      { x: 20, y: 30 },
    ];
    const d = areaSuave(pontos, 100);
    expect(d).toContain('L 20.0 100.0');
    expect(d).toContain('L 0.0 100.0');
    expect(d.trim().endsWith('Z')).toBe(true);
  });
});
