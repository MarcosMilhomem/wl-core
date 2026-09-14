'use client';

/**
 * Tendência do mês — quatro painéis separados, um por métrica, mesmo eixo X.
 *
 * Já passou por duas formas antes desta: as 4 métricas numa linha só (misturava
 * fluxo com estoque numa escala só, produzindo overshoot visual em mês esparso), e um
 * combo de 2 painéis (fluxo em barra embaixo, saldo em linha em cima). As duas ainda
 * colocavam alguma métrica ao lado de outra como se desse pra comparar posição entre
 * elas. Quatro painéis, cada um só com a sua escala, não pedem essa comparação —
 * "faz 4 [painéis] separados mesmo", a pedido direto do usuário. A regra completa,
 * cor por cor, está em docs/design-system.md > "Gráfico de tendência".
 *
 * A curva das duas métricas de saldo é interpolação monotônica (`curvaSvg.ts`), não
 * Catmull-Rom: um mês com um único lançamento no meio de dias zerados fazia a curva
 * antiga ultrapassar o zero pros dois lados do pico, como se o saldo tivesse ficado
 * negativo. Monotônica nunca sai do intervalo dos dois pontos que liga.
 */
import { useId } from 'react';
import { areaSuave, curvaMonotona } from '../lib/curvaSvg';
import { brl, dataBr } from '../lib/formato';
import { METRICAS, type Metrica, type PontoSerie, escalaY, indicesDeTicks } from '../lib/serieFinanceira';
import { Vazio } from './base';

const ROTULO: Record<Metrica, string> = {
  receitas: 'Receita',
  despesas: 'Despesa',
  saldoDia: 'Saldo do dia',
  saldoAcumulado: 'Saldo acumulado',
};

const COR: Record<Metrica, string> = {
  receitas: 'var(--success)',
  despesas: 'var(--danger)',
  // `--brand-accent` fica de fora de propósito: é livre por empresa, e uma marca
  // avermelhada colidiria com `--danger` no painel ao lado. `--text-strong` é
  // neutro e sempre contrasta, em qualquer marca (ver design system).
  saldoAcumulado: 'var(--text-strong)',
  saldoDia: 'var(--text-muted)',
};

const LARGURA = 320;
const ALTURA = 130;
const MARGEM = { esquerda: 46, direita: 8, topo: 8, baixo: 18 };

export function GraficoLinha({ pontos, titulo }: { pontos: PontoSerie[]; titulo: string }) {
  if (pontos.length === 0) {
    return (
      <section className="card">
        <div className="rotulo">{titulo}</div>
        <Vazio mensagem="Nenhum lançamento no período." />
      </section>
    );
  }

  return (
    <div className="grade-graficos">
      {METRICAS.map((m) => (
        <MiniGrafico key={m} metrica={m} pontos={pontos} />
      ))}
    </div>
  );
}

function MiniGrafico({ metrica, pontos }: { metrica: Metrica; pontos: PontoSerie[] }) {
  const uid = useId().replace(/:/g, '');
  const ehBarra = metrica === 'receitas' || metrica === 'despesas';
  const cor = COR[metrica];

  const larguraUtil = LARGURA - MARGEM.esquerda - MARGEM.direita;
  const alturaUtil = ALTURA - MARGEM.topo - MARGEM.baixo;
  const x = (i: number) =>
    pontos.length === 1
      ? MARGEM.esquerda + larguraUtil / 2
      : MARGEM.esquerda + (i / (pontos.length - 1)) * larguraUtil;

  // Barra sobe do zero (só o próprio valor, sem espelhar contra a outra métrica —
  // cada uma tem o painel só pra ela agora); linha inclui o zero pra não parecer
  // que um saldo positivo o tempo todo "oscila do nada".
  const valores = pontos.map((p) => p[metrica]);
  const esc = escalaY(ehBarra ? [0, ...valores] : valores, alturaUtil);
  const y = (v: number) => esc.y(v) + MARGEM.topo;
  const yZero = y(0);

  const ticksY = esc.min === 0 ? [esc.max] : [esc.min, esc.max];
  const ticksX = indicesDeTicks(pontos.length, 4);

  const slot = larguraUtil / pontos.length;
  const larguraBarra = Math.max(2, Math.min(20, slot * 0.6));

  return (
    <section className="card mini-grafico">
      <div className="rotulo">{ROTULO[metrica]}</div>
      <svg className="grafico-linha-svg" viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img" aria-label={ROTULO[metrica]}>
        {metrica === 'saldoAcumulado' ? (
          <defs>
            <linearGradient id={`${uid}-area`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={cor} stopOpacity="0.14" />
              <stop offset="100%" stopColor={cor} stopOpacity="0" />
            </linearGradient>
            <filter id={`${uid}-brilho`} x="-30%" y="-30%" width="160%" height="160%">
              <feDropShadow dx="0" dy="1" stdDeviation="2.2" floodColor={cor} floodOpacity="0.28" />
            </filter>
          </defs>
        ) : null}
        {ehBarra ? (
          <defs>
            <linearGradient id={`${uid}-barra`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={cor} stopOpacity="0.8" />
              <stop offset="100%" stopColor={cor} stopOpacity="0.18" />
            </linearGradient>
          </defs>
        ) : null}

        {ticksY.map((v) => (
          <g key={v}>
            <line x1={MARGEM.esquerda} x2={LARGURA - MARGEM.direita} y1={y(v)} y2={y(v)} className="grafico-linha-grade" />
            <text x={MARGEM.esquerda - 6} y={y(v)} className="grafico-linha-rotulo-y num">
              {brl(v)}
            </text>
          </g>
        ))}
        {esc.min < 0 ? (
          <line x1={MARGEM.esquerda} x2={LARGURA - MARGEM.direita} y1={yZero} y2={yZero} className="grafico-linha-zero" />
        ) : null}

        {ehBarra
          ? pontos.map((p, i) => {
              const v = p[metrica];
              if (v <= 0) return null;
              return (
                <rect
                  key={i}
                  x={x(i) - larguraBarra / 2}
                  y={y(v)}
                  width={larguraBarra}
                  height={Math.max(1, yZero - y(v))}
                  rx={2.5}
                  fill={`url(#${uid}-barra)`}
                >
                  <title>
                    {dataBr(p.data)} — {ROTULO[metrica]}: {brl(v)}
                  </title>
                </rect>
              );
            })
          : (() => {
              const pts = pontos.map((p, i) => ({ x: x(i), y: y(p[metrica]) }));
              return (
                <>
                  {metrica === 'saldoAcumulado' ? (
                    <path d={areaSuave(pts, yZero)} fill={`url(#${uid}-area)`} stroke="none" />
                  ) : null}
                  <path
                    d={curvaMonotona(pts)}
                    fill="none"
                    stroke={cor}
                    strokeWidth={metrica === 'saldoAcumulado' ? 2.5 : 2}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    filter={metrica === 'saldoAcumulado' ? `url(#${uid}-brilho)` : undefined}
                  />
                  {pontos.map((p, i) => (
                    <circle key={i} cx={x(i)} cy={y(p[metrica])} r={2.2} fill={cor} className="grafico-linha-ponto">
                      <title>
                        {dataBr(p.data)} — {ROTULO[metrica]}: {brl(p[metrica])}
                      </title>
                    </circle>
                  ))}
                </>
              );
            })()}

        {ticksX.map((i) => (
          <text key={i} x={x(i)} y={ALTURA - 4} className="grafico-linha-rotulo-x">
            {dataBr(pontos[i].data).slice(0, 5)}
          </text>
        ))}
      </svg>
    </section>
  );
}
