/**
 * Critério de pronto da Fase 4, metade da navegação:
 * "um módulo desligado some da navegação".
 */
import { describe, expect, it } from 'vitest';
import { ITENS, itemAtivo, itensVisiveis, rotaBloqueada } from '../navegacao';

const TODOS = ['catalogo', 'vendas', 'financeiro', 'documentos'];

describe('itensVisiveis', () => {
  it('mostra tudo quando a empresa contratou tudo', () => {
    expect(itensVisiveis(TODOS)).toHaveLength(ITENS.length);
  });

  it('esconde o item do módulo desligado', () => {
    const visiveis = itensVisiveis(['catalogo', 'vendas', 'documentos']);
    expect(visiveis.map((i) => i.rotulo)).not.toContain('Financeiro');
    expect(visiveis.map((i) => i.rotulo)).toContain('Catálogo');
  });

  it('duas empresas, um módulo ligado só em uma', () => {
    // O teste end-to-end que o plano pede, na camada onde a decisão é tomada.
    const empresaA = itensVisiveis(TODOS).map((i) => i.rotulo);
    const empresaB = itensVisiveis(['catalogo']).map((i) => i.rotulo);

    expect(empresaA).toContain('Financeiro');
    expect(empresaB).not.toContain('Financeiro');
    expect(empresaB).toContain('Catálogo');
  });

  it('Início e Configurações nunca somem', () => {
    // Esconder qualquer um dos dois deixaria a empresa sem porta de entrada
    // nem lugar para religar o que desligou.
    const semNada = itensVisiveis([]).map((i) => i.rotulo);
    expect(semNada).toEqual(['Início', 'Configurações']);
  });
});

describe('itemAtivo', () => {
  it('acende o item exato', () => {
    expect(itemAtivo('/painel')?.rotulo).toBe('Início');
    expect(itemAtivo('/painel/financeiro')?.rotulo).toBe('Financeiro');
  });

  it('acende o pai numa sub-rota', () => {
    expect(itemAtivo('/painel/catalogo/produtos/123')?.rotulo).toBe('Catálogo');
  });

  it('prefere o mais específico — /painel não rouba de /painel/catalogo', () => {
    expect(itemAtivo('/painel/catalogo')?.rotulo).toBe('Catálogo');
  });

  it('rota desconhecida não acende nada', () => {
    expect(itemAtivo('/outro/lugar')).toBeUndefined();
  });

  it('considera só os itens visíveis quando recebe a lista', () => {
    const visiveis = itensVisiveis(['catalogo']);
    expect(itemAtivo('/painel/financeiro', visiveis)).toBeUndefined();
  });
});

describe('rotaBloqueada', () => {
  it('bloqueia quem chegou por URL direta num módulo desligado', () => {
    expect(rotaBloqueada('/painel/financeiro', ['catalogo'])).toBe(true);
    expect(rotaBloqueada('/painel/financeiro', TODOS)).toBe(false);
  });

  it('não bloqueia rota sem módulo', () => {
    expect(rotaBloqueada('/painel', [])).toBe(false);
    expect(rotaBloqueada('/painel/configuracoes', [])).toBe(false);
  });

  it('bloqueia sub-rota do módulo desligado', () => {
    expect(rotaBloqueada('/painel/catalogo/produtos/9', [])).toBe(true);
  });
});
