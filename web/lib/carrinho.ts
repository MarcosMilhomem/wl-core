/**
 * Carrinho da venda rápida.
 *
 * Lógica pura, sem React e sem DOM: o que decide preço e total precisa ser testável
 * sem montar tela. Dinheiro em centavos (inteiro) dentro do carrinho — somar float e
 * arredondar no fim é como se perde um centavo por venda até alguém reclamar.
 */

export type ItemCatalogo = {
  id: string;
  nome: string;
  preco: string;
  tipo: 'produto' | 'servico';
  controla_estoque?: boolean;
  estoque_atual?: string;
};

export type ItemCarrinho = {
  /** Chave da linha: tipo + id, para produto e serviço de mesmo id não colidirem. */
  chave: string;
  id: string;
  nome: string;
  tipo: 'produto' | 'servico';
  precoCentavos: number;
  quantidade: number;
  controlaEstoque: boolean;
  estoqueDisponivel: number | null;
};

export type FormaPagamento = 'PIX' | 'CARTAO_CREDITO' | 'CARTAO_DEBITO' | 'DINHEIRO' | 'FIADO';

export const FORMAS: { valor: FormaPagamento; rotulo: string }[] = [
  { valor: 'PIX', rotulo: 'Pix' },
  { valor: 'DINHEIRO', rotulo: 'Dinheiro' },
  { valor: 'CARTAO_DEBITO', rotulo: 'Débito' },
  { valor: 'CARTAO_CREDITO', rotulo: 'Crédito' },
  { valor: 'FIADO', rotulo: 'Fiado' },
];

/** "12.50" → 1250. Evita `Number(x) * 100`, que erra em 0.07 e amigos. */
export function paraCentavos(valor: string | number): number {
  const texto = String(valor).trim().replace(',', '.');
  const [inteiro, decimal = ''] = texto.split('.');
  const centavos = (decimal + '00').slice(0, 2);
  const sinal = inteiro.trim().startsWith('-') ? -1 : 1;
  const n = Math.abs(Number(inteiro) || 0) * 100 + Number(centavos || 0);
  return sinal * n;
}

export function deCentavos(centavos: number): string {
  return (centavos / 100).toFixed(2);
}

export function chaveDe(item: { id: string; tipo: 'produto' | 'servico' }): string {
  return `${item.tipo}:${item.id}`;
}

export function adicionar(
  carrinho: ItemCarrinho[],
  item: ItemCatalogo,
  quantidade = 1,
): ItemCarrinho[] {
  const chave = chaveDe(item);
  const existente = carrinho.find((i) => i.chave === chave);

  // Bipar o mesmo produto duas vezes soma na linha, não cria uma segunda.
  if (existente) {
    return carrinho.map((i) =>
      i.chave === chave ? { ...i, quantidade: i.quantidade + quantidade } : i,
    );
  }

  return [
    ...carrinho,
    {
      chave,
      id: item.id,
      nome: item.nome,
      tipo: item.tipo,
      precoCentavos: paraCentavos(item.preco),
      quantidade,
      controlaEstoque: Boolean(item.controla_estoque),
      estoqueDisponivel:
        item.controla_estoque && item.estoque_atual !== undefined
          ? Number(item.estoque_atual)
          : null,
    },
  ];
}

export function alterarQuantidade(
  carrinho: ItemCarrinho[],
  chave: string,
  quantidade: number,
): ItemCarrinho[] {
  // Zerar remove: é o gesto natural de quem errou a quantidade.
  if (quantidade <= 0) return carrinho.filter((i) => i.chave !== chave);
  return carrinho.map((i) => (i.chave === chave ? { ...i, quantidade } : i));
}

export function remover(carrinho: ItemCarrinho[], chave: string): ItemCarrinho[] {
  return carrinho.filter((i) => i.chave !== chave);
}

export function subtotalCentavos(carrinho: ItemCarrinho[]): number {
  return carrinho.reduce((soma, i) => soma + i.precoCentavos * i.quantidade, 0);
}

export function totalCentavos(carrinho: ItemCarrinho[], descontoCentavos = 0): number {
  return Math.max(0, subtotalCentavos(carrinho) - descontoCentavos);
}

/**
 * Itens cuja quantidade passou do estoque conhecido.
 *
 * Aviso local, não autorização: quem recusa a venda é o banco, dentro da transação
 * (ADR 0006). Aqui só evitamos que o operador descubra o problema depois de digitar
 * o pagamento inteiro.
 */
export function semEstoque(carrinho: ItemCarrinho[]): ItemCarrinho[] {
  return carrinho.filter(
    (i) => i.controlaEstoque && i.estoqueDisponivel !== null && i.quantidade > i.estoqueDisponivel,
  );
}

export type Pagamento = { forma: FormaPagamento; valorCentavos: number };

export function totalPago(pagamentos: Pagamento[]): number {
  return pagamentos.reduce((soma, p) => soma + p.valorCentavos, 0);
}

export function falta(carrinho: ItemCarrinho[], pagamentos: Pagamento[], desconto = 0): number {
  return totalCentavos(carrinho, desconto) - totalPago(pagamentos);
}

export function exigeCliente(pagamentos: Pagamento[]): boolean {
  // Espelha a validação do backend: fiado sem cliente é dívida sem devedor.
  return pagamentos.some((p) => p.forma === 'FIADO');
}

export type ProblemaVenda = { campo: string; mensagem: string };

/** Tudo que impede fechar a venda, para a tela mostrar antes de tentar. */
export function validar(
  carrinho: ItemCarrinho[],
  pagamentos: Pagamento[],
  clienteId: string | null,
  descontoCentavos = 0,
): ProblemaVenda[] {
  const problemas: ProblemaVenda[] = [];

  if (carrinho.length === 0) {
    problemas.push({ campo: 'itens', mensagem: 'Adicione ao menos um item.' });
  }
  if (descontoCentavos > subtotalCentavos(carrinho)) {
    problemas.push({ campo: 'desconto', mensagem: 'Desconto maior que o total.' });
  }
  if (pagamentos.length === 0) {
    problemas.push({ campo: 'pagamentos', mensagem: 'Informe como o cliente vai pagar.' });
  }

  const diferenca = falta(carrinho, pagamentos, descontoCentavos);
  if (pagamentos.length > 0 && diferenca !== 0) {
    problemas.push({
      campo: 'pagamentos',
      mensagem:
        diferenca > 0
          ? `Faltam R$ ${deCentavos(diferenca).replace('.', ',')} para fechar.`
          : `Passou R$ ${deCentavos(-diferenca).replace('.', ',')} do total.`,
    });
  }
  if (exigeCliente(pagamentos) && !clienteId) {
    problemas.push({ campo: 'cliente', mensagem: 'Venda fiado precisa de cliente.' });
  }

  return problemas;
}

/** Formato que `POST /vendas/` espera. */
export function montarPayload(
  carrinho: ItemCarrinho[],
  pagamentos: Pagamento[],
  clienteId: string | null,
  descontoCentavos = 0,
  observacao?: string,
) {
  return {
    cliente_id: clienteId,
    itens: carrinho.map((i) => ({
      produto_id: i.tipo === 'produto' ? i.id : null,
      servico_id: i.tipo === 'servico' ? i.id : null,
      quantidade: String(i.quantidade),
    })),
    pagamentos: pagamentos.map((p) => ({
      forma: p.forma,
      valor: deCentavos(p.valorCentavos),
    })),
    desconto: deCentavos(descontoCentavos),
    observacao: observacao || null,
  };
}
