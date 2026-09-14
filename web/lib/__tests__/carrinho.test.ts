/**
 * Carrinho da venda rápida.
 *
 * O que erra em PDV é aritmética de dinheiro e a soma dos pagamentos. Por isso este
 * arquivo existe antes da tela: ele testa a decisão, não o desenho.
 */
import { describe, expect, it } from 'vitest';
import {
  type ItemCatalogo,
  adicionar,
  alterarQuantidade,
  deCentavos,
  exigeCliente,
  falta,
  montarPayload,
  paraCentavos,
  remover,
  semEstoque,
  subtotalCentavos,
  totalCentavos,
  validar,
} from '../carrinho';

const espetinho: ItemCatalogo = {
  id: 'p1',
  nome: 'Espetinho',
  preco: '12.00',
  tipo: 'produto',
  controla_estoque: true,
  estoque_atual: '10',
};

const servico: ItemCatalogo = {
  id: 's1',
  nome: 'Troca de óleo',
  preco: '80.00',
  tipo: 'servico',
};

describe('paraCentavos', () => {
  it('converte sem erro de ponto flutuante', () => {
    expect(paraCentavos('12.00')).toBe(1200);
    expect(paraCentavos('0.07')).toBe(7);
    expect(paraCentavos('1234.56')).toBe(123456);
  });

  it('aceita vírgula, como o brasileiro digita', () => {
    expect(paraCentavos('12,50')).toBe(1250);
  });

  it('completa casas faltantes', () => {
    expect(paraCentavos('12.5')).toBe(1250);
    expect(paraCentavos('12')).toBe(1200);
  });

  it('não quebra com entrada vazia ou inválida', () => {
    expect(paraCentavos('')).toBe(0);
    expect(paraCentavos('abc')).toBe(0);
  });

  it('sobrevive à volta para string', () => {
    // 0.1 + 0.2 em float daria 0.30000000000000004; em centavos, não há o que arredondar.
    expect(deCentavos(paraCentavos('0.10') + paraCentavos('0.20'))).toBe('0.30');
  });
});

describe('adicionar', () => {
  it('bipar o mesmo produto duas vezes soma na linha', () => {
    let carrinho = adicionar([], espetinho);
    carrinho = adicionar(carrinho, espetinho);
    expect(carrinho).toHaveLength(1);
    expect(carrinho[0].quantidade).toBe(2);
  });

  it('produto e serviço de mesmo id não colidem', () => {
    const mesmoId: ItemCatalogo = { ...servico, id: 'p1' };
    const carrinho = adicionar(adicionar([], espetinho), mesmoId);
    expect(carrinho).toHaveLength(2);
  });

  it('guarda o estoque conhecido no momento em que entrou', () => {
    const carrinho = adicionar([], espetinho);
    expect(carrinho[0].estoqueDisponivel).toBe(10);
    expect(carrinho[0].controlaEstoque).toBe(true);
  });

  it('serviço não carrega estoque', () => {
    const carrinho = adicionar([], servico);
    expect(carrinho[0].estoqueDisponivel).toBeNull();
    expect(carrinho[0].controlaEstoque).toBe(false);
  });

  it('não altera o carrinho recebido', () => {
    const original = adicionar([], espetinho);
    adicionar(original, espetinho);
    expect(original[0].quantidade).toBe(1);
  });
});

describe('alterarQuantidade', () => {
  it('zerar remove a linha', () => {
    const carrinho = adicionar([], espetinho);
    expect(alterarQuantidade(carrinho, carrinho[0].chave, 0)).toEqual([]);
  });

  it('negativo também remove', () => {
    const carrinho = adicionar([], espetinho);
    expect(alterarQuantidade(carrinho, carrinho[0].chave, -3)).toEqual([]);
  });

  it('remover tira só a linha certa', () => {
    const carrinho = adicionar(adicionar([], espetinho), servico);
    const depois = remover(carrinho, carrinho[0].chave);
    expect(depois).toHaveLength(1);
    expect(depois[0].nome).toBe('Troca de óleo');
  });
});

describe('totais', () => {
  it('soma itens e quantidades', () => {
    let carrinho = adicionar([], espetinho, 3);
    carrinho = adicionar(carrinho, servico);
    expect(subtotalCentavos(carrinho)).toBe(3 * 1200 + 8000);
  });

  it('desconto entra no total', () => {
    const carrinho = adicionar([], espetinho, 2);
    expect(totalCentavos(carrinho, 400)).toBe(2000);
  });

  it('desconto maior que o subtotal não gera total negativo', () => {
    const carrinho = adicionar([], espetinho);
    expect(totalCentavos(carrinho, 999999)).toBe(0);
  });

  it('carrinho vazio soma zero', () => {
    expect(subtotalCentavos([])).toBe(0);
  });
});

describe('semEstoque', () => {
  it('avisa quando a quantidade passa do disponível', () => {
    const carrinho = adicionar([], espetinho, 11);
    expect(semEstoque(carrinho).map((i) => i.nome)).toEqual(['Espetinho']);
  });

  it('não avisa dentro do disponível', () => {
    expect(semEstoque(adicionar([], espetinho, 10))).toEqual([]);
  });

  it('produto sem controle de estoque nunca avisa', () => {
    const cafe: ItemCatalogo = { ...espetinho, controla_estoque: false };
    expect(semEstoque(adicionar([], cafe, 999))).toEqual([]);
  });
});

describe('validar', () => {
  const carrinho = adicionar([], espetinho, 3); // R$ 36,00

  it('venda fechada e paga não tem problema', () => {
    const pagamentos = [{ forma: 'PIX' as const, valorCentavos: 3600 }];
    expect(validar(carrinho, pagamentos, null)).toEqual([]);
  });

  it('carrinho vazio é problema', () => {
    expect(validar([], [], null).map((p) => p.campo)).toContain('itens');
  });

  it('pagamento a menos diz quanto falta', () => {
    const problemas = validar(carrinho, [{ forma: 'PIX', valorCentavos: 3000 }], null);
    expect(problemas[0].mensagem).toContain('Faltam R$ 6,00');
  });

  it('pagamento a mais também é recusado', () => {
    // O backend exige soma exata; avisar aqui evita o 422 depois de digitar tudo.
    const problemas = validar(carrinho, [{ forma: 'PIX', valorCentavos: 4000 }], null);
    expect(problemas[0].mensagem).toContain('Passou R$ 4,00');
  });

  it('pagamento dividido em duas formas fecha', () => {
    const pagamentos = [
      { forma: 'PIX' as const, valorCentavos: 2000 },
      { forma: 'DINHEIRO' as const, valorCentavos: 1600 },
    ];
    expect(validar(carrinho, pagamentos, null)).toEqual([]);
  });

  it('fiado sem cliente é recusado', () => {
    const problemas = validar(carrinho, [{ forma: 'FIADO', valorCentavos: 3600 }], null);
    expect(problemas.map((p) => p.campo)).toContain('cliente');
  });

  it('fiado com cliente passa', () => {
    expect(validar(carrinho, [{ forma: 'FIADO', valorCentavos: 3600 }], 'c1')).toEqual([]);
  });

  it('desconto maior que o subtotal é recusado', () => {
    const problemas = validar(carrinho, [{ forma: 'PIX', valorCentavos: 0 }], null, 999999);
    expect(problemas.map((p) => p.campo)).toContain('desconto');
  });
});

describe('falta e exigeCliente', () => {
  it('falta zera quando fecha', () => {
    const carrinho = adicionar([], espetinho, 2);
    expect(falta(carrinho, [{ forma: 'PIX', valorCentavos: 2400 }])).toBe(0);
  });

  it('exigeCliente detecta fiado misturado com outra forma', () => {
    expect(
      exigeCliente([
        { forma: 'PIX', valorCentavos: 1000 },
        { forma: 'FIADO', valorCentavos: 1400 },
      ]),
    ).toBe(true);
  });
});

describe('montarPayload', () => {
  it('monta no formato que a API espera', () => {
    let carrinho = adicionar([], espetinho, 3);
    carrinho = adicionar(carrinho, servico);
    const payload = montarPayload(
      carrinho,
      [{ forma: 'PIX', valorCentavos: 11600 }],
      'c1',
      0,
      'sem cebola',
    );

    expect(payload).toEqual({
      cliente_id: 'c1',
      itens: [
        { produto_id: 'p1', servico_id: null, quantidade: '3' },
        { produto_id: null, servico_id: 's1', quantidade: '1' },
      ],
      pagamentos: [{ forma: 'PIX', valor: '116.00' }],
      desconto: '0.00',
      observacao: 'sem cebola',
    });
  });

  it('observação vazia vira null, não string vazia', () => {
    expect(montarPayload([], [], null).observacao).toBeNull();
  });
});
