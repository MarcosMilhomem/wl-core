'use client';

/**
 * Barras horizontais por categoria.
 *
 * A cor de cada barra vem de `Categoria.cor`, definida pelo cliente no cadastro — não é
 * cor de marca nem cor semântica: é dado. O gráfico nunca inventa paleta.
 */
import { brl } from '../lib/formato';
import { Vazio } from './base';

export type LinhaCategoria = {
  categoria_id: string | null;
  categoria_nome: string;
  cor: string;
  tipo: 'RECEITA' | 'DESPESA';
  total: string;
  quantidade: number;
};

/** Só hex entra: uma cor livre vinda do banco seria injeção de estilo. */
const HEX = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
const COR_PADRAO = 'var(--text-disabled)';

export function corSegura(cor: string | null | undefined): string {
  return cor && HEX.test(cor) ? cor : COR_PADRAO;
}

export function proporcoes(linhas: LinhaCategoria[]): number[] {
  const valores = linhas.map((l) => Math.abs(Number(l.total) || 0));
  const maior = Math.max(...valores, 0);
  // Tudo zerado: barras vazias em vez de divisão por zero.
  return valores.map((v) => (maior > 0 ? (v / maior) * 100 : 0));
}

export function GraficoCategorias({
  linhas,
  titulo,
}: {
  linhas: LinhaCategoria[];
  titulo: string;
}) {
  if (linhas.length === 0) {
    return (
      <section className="card">
        <div className="rotulo">{titulo}</div>
        <Vazio mensagem="Nenhum lançamento no período." />
      </section>
    );
  }

  const larguras = proporcoes(linhas);

  return (
    <section className="card">
      <div className="rotulo">{titulo}</div>
      <ul className="grafico">
        {linhas.map((linha, i) => (
          <li key={`${linha.categoria_id ?? 'sem'}-${linha.tipo}`}>
            <div className="grafico-topo">
              <span className="grafico-nome">{linha.categoria_nome}</span>
              <span className="valor">{brl(linha.total)}</span>
            </div>
            <div className="grafico-trilho">
              <div
                className="grafico-barra"
                style={{ width: `${larguras[i]}%`, background: corSegura(linha.cor) }}
              />
            </div>
            <div className="caption">
              {linha.quantidade} {linha.quantidade === 1 ? 'lançamento' : 'lançamentos'}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
