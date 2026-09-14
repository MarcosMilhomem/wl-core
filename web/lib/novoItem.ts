/**
 * Payload de cadastro no catálogo — produto, serviço ou cliente.
 *
 * Isolado do formulário (`app/painel/catalogo/NovoItem.tsx`) para o mesmo motivo de
 * sempre neste projeto: um payload que não bate com o schema do backend (`ProdutoIn`,
 * `ServicoIn`, `ClienteIn`) só aparece depois de digitar tudo e apertar salvar. Aqui é
 * testável sem montar tela.
 */
import {
  formatarMoedaAoSair,
  formatarQuantidadeAoSair,
  moedaParaApi,
  quantidadeParaApi,
} from './numero';

export type TipoNovoItem = 'produto' | 'servico' | 'cliente';

export type CamposNovoItem = {
  nome: string;
  preco: string;
  codigoBarras: string;
  controlaEstoque: boolean;
  estoqueInicial: string;
  estoqueMinimo: string;
  duracao: string;
  telefone: string;
  documento: string;
};

export type ProblemaNovoItem = { campo: string; mensagem: string };

/** O item como a API devolve, para preencher o formulário na edição. */
export type ItemExistente = {
  id: string;
  nome: string;
  preco?: string;
  codigo_barras?: string | null;
  controla_estoque?: boolean;
  estoque_atual?: string;
  estoque_minimo?: string;
  duracao_minutos?: number | null;
  telefone?: string | null;
  documento?: string | null;
};

export const CAMPOS_VAZIOS: CamposNovoItem = {
  nome: '',
  preco: '',
  codigoBarras: '',
  controlaEstoque: true,
  estoqueInicial: '0',
  estoqueMinimo: '0',
  duracao: '',
  telefone: '',
  documento: '',
};

/**
 * Item vindo da API → campos do formulário.
 *
 * Os números voltam em formato de API (ponto decimal) e os campos são de digitação
 * brasileira; `formatar*AoSair` reformata, mas só quando o campo perde o foco — e na
 * edição ele nasce preenchido sem nunca ter recebido foco. Por isso a conversão é
 * feita aqui, na entrada.
 */
export function camposDoItem(item: ItemExistente): CamposNovoItem {
  return {
    ...CAMPOS_VAZIOS,
    nome: item.nome,
    preco: item.preco ? formatarMoedaAoSair(item.preco) : '',
    codigoBarras: item.codigo_barras ?? '',
    controlaEstoque: item.controla_estoque ?? true,
    // Estoque não é editável na edição (só por ajuste, que gera movimento), mas o
    // mínimo é: ele é configuração do produto, não saldo.
    estoqueInicial: item.estoque_atual ? formatarQuantidadeAoSair(item.estoque_atual) : '0',
    estoqueMinimo: item.estoque_minimo ? formatarQuantidadeAoSair(item.estoque_minimo) : '0',
    duracao: item.duracao_minutos != null ? String(item.duracao_minutos) : '',
    telefone: item.telefone ?? '',
    documento: item.documento ?? '',
  };
}

export function validarNovoItem(tipo: TipoNovoItem, c: CamposNovoItem): ProblemaNovoItem[] {
  const problemas: ProblemaNovoItem[] = [];
  if (!c.nome.trim()) {
    problemas.push({ campo: 'nome', mensagem: 'Informe o nome.' });
  }
  if (tipo !== 'cliente' && !c.preco.trim()) {
    problemas.push({ campo: 'preco', mensagem: 'Informe o preço.' });
  }
  return problemas;
}

/** Vazio vira `null`: o backend trata campo opcional ausente, não string vazia. */
function ouNulo(v: string): string | null {
  return v.trim() ? v : null;
}

export function montarPayloadNovoItem(tipo: TipoNovoItem, c: CamposNovoItem): object {
  if (tipo === 'produto') {
    return {
      nome: c.nome,
      // Ponto decimal sempre, mesmo que a pessoa tenha digitado com vírgula — é o que
      // o Decimal do backend exige (ver lib/numero.ts).
      preco: moedaParaApi(c.preco),
      codigo_barras: ouNulo(c.codigoBarras),
      controla_estoque: c.controlaEstoque,
      // Sem controle de estoque, os dois campos não têm sentido — a API os ignora,
      // mas zerar aqui evita mandar um valor "10" que ninguém vai olhar.
      estoque_atual: c.controlaEstoque ? quantidadeParaApi(c.estoqueInicial || '0') : '0',
      estoque_minimo: c.controlaEstoque ? quantidadeParaApi(c.estoqueMinimo || '0') : '0',
    };
  }
  if (tipo === 'servico') {
    return {
      nome: c.nome,
      preco: moedaParaApi(c.preco),
      duracao_minutos: c.duracao.trim() ? Number(c.duracao) : null,
    };
  }
  return {
    nome: c.nome,
    telefone: ouNulo(c.telefone),
    documento: ouNulo(c.documento),
  };
}
