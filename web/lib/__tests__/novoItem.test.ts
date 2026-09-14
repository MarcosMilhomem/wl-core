import { describe, expect, it } from 'vitest';
import {
  type CamposNovoItem,
  montarPayloadNovoItem,
  validarNovoItem,
} from '../novoItem';

const vazio: CamposNovoItem = {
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

describe('validarNovoItem', () => {
  it('exige nome em qualquer tipo', () => {
    expect(validarNovoItem('cliente', vazio).map((p) => p.campo)).toContain('nome');
  });

  it('exige preço em produto e serviço, não em cliente', () => {
    const comNome = { ...vazio, nome: 'Espetinho' };
    expect(validarNovoItem('produto', comNome).map((p) => p.campo)).toContain('preco');
    expect(validarNovoItem('servico', comNome).map((p) => p.campo)).toContain('preco');
    expect(validarNovoItem('cliente', comNome)).toEqual([]);
  });

  it('passa com nome e preço preenchidos', () => {
    const ok = { ...vazio, nome: 'Espetinho', preco: '12.00' };
    expect(validarNovoItem('produto', ok)).toEqual([]);
  });
});

describe('montarPayloadNovoItem — produto', () => {
  it('monta o payload completo com estoque', () => {
    const c: CamposNovoItem = {
      ...vazio,
      nome: 'Espetinho',
      preco: '12.00',
      codigoBarras: '7891000100103',
      controlaEstoque: true,
      estoqueInicial: '10',
      estoqueMinimo: '2',
    };
    expect(montarPayloadNovoItem('produto', c)).toEqual({
      nome: 'Espetinho',
      preco: '12.00',
      codigo_barras: '7891000100103',
      controla_estoque: true,
      estoque_atual: '10',
      estoque_minimo: '2',
    });
  });

  it('preço digitado com vírgula, como todo mundo digita, chega com ponto na API', () => {
    // Sem a conversão, "12,50" iria direto pro Decimal do Pydantic e quebraria a
    // validação — vírgula não é separador decimal válido em Python.
    const c: CamposNovoItem = { ...vazio, nome: 'X', preco: '1.234,50' };
    expect((montarPayloadNovoItem('produto', c) as any).preco).toBe('1234.50');
  });

  it('estoque digitado com vírgula também converte para a API', () => {
    const c: CamposNovoItem = {
      ...vazio,
      nome: 'X',
      preco: '1,00',
      estoqueInicial: '0,350',
    };
    expect((montarPayloadNovoItem('produto', c) as any).estoque_atual).toBe('0.35');
  });

  it('código de barras vazio vira null, não string vazia', () => {
    const c: CamposNovoItem = { ...vazio, nome: 'X', preco: '1.00' };
    expect((montarPayloadNovoItem('produto', c) as any).codigo_barras).toBeNull();
  });

  it('sem controlar estoque, zera os dois campos mesmo que preenchidos', () => {
    // Evita mandar um "10" que ninguém vai olhar quando o interruptor está desligado.
    const c: CamposNovoItem = {
      ...vazio,
      nome: 'Café coado',
      preco: '3.00',
      controlaEstoque: false,
      estoqueInicial: '999',
      estoqueMinimo: '50',
    };
    const payload = montarPayloadNovoItem('produto', c) as any;
    expect(payload.controla_estoque).toBe(false);
    expect(payload.estoque_atual).toBe('0');
    expect(payload.estoque_minimo).toBe('0');
  });

  it('campo de estoque vazio cai para "0"', () => {
    const c: CamposNovoItem = {
      ...vazio,
      nome: 'X',
      preco: '1.00',
      estoqueInicial: '',
      estoqueMinimo: '',
    };
    const payload = montarPayloadNovoItem('produto', c) as any;
    expect(payload.estoque_atual).toBe('0');
    expect(payload.estoque_minimo).toBe('0');
  });
});

describe('montarPayloadNovoItem — serviço', () => {
  it('duração vazia vira null', () => {
    const c: CamposNovoItem = { ...vazio, nome: 'Troca de óleo', preco: '80.00' };
    expect(montarPayloadNovoItem('servico', c)).toEqual({
      nome: 'Troca de óleo',
      preco: '80.00',
      duracao_minutos: null,
    });
  });

  it('duração preenchida vira número', () => {
    const c: CamposNovoItem = { ...vazio, nome: 'X', preco: '1', duracao: '30' };
    expect((montarPayloadNovoItem('servico', c) as any).duracao_minutos).toBe(30);
  });
});

describe('montarPayloadNovoItem — cliente', () => {
  it('não inclui preço; opcionais vazios viram null', () => {
    const c: CamposNovoItem = { ...vazio, nome: 'Maria' };
    expect(montarPayloadNovoItem('cliente', c)).toEqual({
      nome: 'Maria',
      telefone: null,
      documento: null,
    });
  });

  it('preenche telefone e documento quando dados', () => {
    const c: CamposNovoItem = {
      ...vazio,
      nome: 'Maria',
      telefone: '11988887777',
      documento: '123.456.789-00',
    };
    expect(montarPayloadNovoItem('cliente', c)).toEqual({
      nome: 'Maria',
      telefone: '11988887777',
      documento: '123.456.789-00',
    });
  });
});
