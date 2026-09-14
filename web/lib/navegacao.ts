/**
 * Quais itens a navegação mostra, dado o que a empresa contratou.
 *
 * Função pura, sem React: é a regra do critério de pronto da Fase 4 ("módulo desligado
 * some da navegação") e merece ser testada sem montar componente.
 */
export type ItemNav = {
  href: string;
  rotulo: string;
  /** Módulo de `EmpresaModulo` que habilita este item. Ausente = sempre visível. */
  modulo?: string;
  icone: string;
  /**
   * Casa só na rota idêntica, sem sub-rotas.
   * Necessário para `/painel`, que é prefixo de todas as outras — sem isto, "Início"
   * acenderia em qualquer página do painel.
   */
  exato?: boolean;
};

/**
 * Ordem fixa. Início e Configurações não dependem de módulo: o primeiro é a porta de
 * entrada e o segundo é onde se liga o resto — esconder qualquer um dos dois deixaria
 * a empresa sem saída.
 */
export const ITENS: ItemNav[] = [
  { href: '/painel', rotulo: 'Início', icone: 'inicio', exato: true },
  { href: '/painel/pdv', rotulo: 'Fila de pedidos', modulo: 'vendas', icone: 'pdv' },
  { href: '/painel/catalogo', rotulo: 'Catálogo', modulo: 'catalogo', icone: 'catalogo' },
  { href: '/painel/financeiro', rotulo: 'Financeiro', modulo: 'financeiro', icone: 'financeiro' },
  { href: '/painel/documentos', rotulo: 'Documentos', modulo: 'documentos', icone: 'documentos' },
  { href: '/painel/configuracoes', rotulo: 'Configurações', icone: 'config' },
];

export function itensVisiveis(modulosAtivos: Iterable<string>): ItemNav[] {
  const ativos = new Set(modulosAtivos);
  return ITENS.filter((item) => !item.modulo || ativos.has(item.modulo));
}

/**
 * O item da navegação correspondente à rota atual.
 * `/painel/catalogo/produtos` acende "Catálogo"; `/painel` só acende "Início".
 */
export function itemAtivo(caminho: string, itens: ItemNav[] = ITENS): ItemNav | undefined {
  const candidatos = itens.filter((item) =>
    item.exato ? caminho === item.href : caminho === item.href || caminho.startsWith(`${item.href}/`),
  );
  // O mais específico vence: sem isto, "/painel/catalogo" acenderia "Início" também.
  return candidatos.sort((a, b) => b.href.length - a.href.length)[0];
}

/** Uma rota alcançada por URL direta pertence a um módulo não contratado? */
export function rotaBloqueada(caminho: string, modulosAtivos: Iterable<string>): boolean {
  const item = itemAtivo(caminho);
  if (!item?.modulo) return false;
  return !new Set(modulosAtivos).has(item.modulo);
}
