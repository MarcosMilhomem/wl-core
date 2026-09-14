/**
 * Tipos e regras de apresentação do painel do fornecedor.
 *
 * Funções puras aqui, para serem testadas sem montar componente — mesma abordagem da
 * navegação (lib/navegacao.ts).
 */

export type Situacao = 'TESTE' | 'ATIVA' | 'INADIMPLENTE' | 'SUSPENSA' | 'CANCELADA';
export type StatusCobranca = 'PENDENTE' | 'PAGA' | 'VENCIDA' | 'CANCELADA';

export type EmpresaPlataforma = {
  id: string;
  nome: string;
  documento: string | null;
  situacao: Situacao;
  ativa: boolean;
  criada_em: string;
  nome_exibicao: string | null;
  brand_accent: string | null;
  modulos_ativos: string[];
  usuarios: number;
  plano: string | null;
  mensalidade: string | null;
  cobrancas_abertas: number;
  /** Conta do proprietário conferida pelo fornecedor — é o que destrava assinar
   * documento no painel do cliente. Verificar identidade é ato de quem vende o
   * sistema; uma conta que se autoverifica não confirma nada. */
  proprietario_verificado: boolean;
};

export type Panorama = {
  empresas: number;
  ativas: number;
  em_teste: number;
  inadimplentes: number;
  suspensas: number;
  receita_mensal_contratada: string;
  cobrancas_abertas: number;
  valor_em_aberto: string;
};

export const SITUACOES: Situacao[] = [
  'TESTE',
  'ATIVA',
  'INADIMPLENTE',
  'SUSPENSA',
  'CANCELADA',
];

export const ROTULO_SITUACAO: Record<Situacao, string> = {
  TESTE: 'Em teste',
  ATIVA: 'Ativa',
  INADIMPLENTE: 'Inadimplente',
  SUSPENSA: 'Suspensa',
  CANCELADA: 'Cancelada',
};

/**
 * Cor do badge de situação. Usa a paleta semântica, nunca a marca — e note que a marca
 * aqui seria ainda mais errada que de costume: no painel do fornecedor, a marca aplicada
 * é a da *empresa dele*, e pintar a situação de um cliente com ela não diria nada.
 */
export const TOM_SITUACAO: Record<Situacao, 'pago' | 'recorrente' | 'vencido'> = {
  TESTE: 'recorrente',
  ATIVA: 'pago',
  INADIMPLENTE: 'vencido',
  SUSPENSA: 'vencido',
  CANCELADA: 'vencido',
};

export const TODOS_MODULOS = ['catalogo', 'vendas', 'financeiro', 'documentos'] as const;

export const NOME_MODULO: Record<string, string> = {
  catalogo: 'Catálogo',
  vendas: 'PDV e vendas',
  financeiro: 'Financeiro',
  documentos: 'Documentos',
};

/** Situações em que a empresa continua entrando no sistema. Espelha o backend. */
const LIBERADAS: Situacao[] = ['TESTE', 'ATIVA', 'INADIMPLENTE'];

export function empresaTemAcesso(situacao: Situacao): boolean {
  return LIBERADAS.includes(situacao);
}

/** O que precisa de atenção primeiro: inadimplente e suspensa no topo. */
export function ordenarPorAtencao(empresas: EmpresaPlataforma[]): EmpresaPlataforma[] {
  const peso: Record<Situacao, number> = {
    INADIMPLENTE: 0,
    SUSPENSA: 1,
    TESTE: 2,
    ATIVA: 3,
    CANCELADA: 4,
  };
  return [...empresas].sort((a, b) => {
    const d = peso[a.situacao] - peso[b.situacao];
    if (d !== 0) return d;
    // Empate: quem tem mais cobrança aberta aparece antes.
    if (b.cobrancas_abertas !== a.cobrancas_abertas) {
      return b.cobrancas_abertas - a.cobrancas_abertas;
    }
    return a.nome.localeCompare(b.nome, 'pt-BR');
  });
}

/**
 * Transições de situação oferecidas na interface.
 * A API aceita qualquer uma; a tela só oferece o que faz sentido a partir de onde está.
 */
export function proximasSituacoes(atual: Situacao): Situacao[] {
  switch (atual) {
    case 'TESTE':
      return ['ATIVA', 'CANCELADA'];
    case 'ATIVA':
      return ['INADIMPLENTE', 'SUSPENSA', 'CANCELADA'];
    case 'INADIMPLENTE':
      return ['ATIVA', 'SUSPENSA', 'CANCELADA'];
    case 'SUSPENSA':
      return ['ATIVA', 'CANCELADA'];
    case 'CANCELADA':
      return [];
  }
}
