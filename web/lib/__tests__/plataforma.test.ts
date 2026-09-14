/**
 * Regras de apresentação do painel do fornecedor.
 * Mesma abordagem da navegação: função pura, testada sem montar componente.
 */
import { describe, expect, it } from 'vitest';
import {
  type EmpresaPlataforma,
  type Situacao,
  empresaTemAcesso,
  ordenarPorAtencao,
  proximasSituacoes,
} from '../plataforma';

function empresa(
  nome: string,
  situacao: Situacao,
  cobrancas_abertas = 0,
): EmpresaPlataforma {
  return {
    id: nome,
    nome,
    documento: null,
    situacao,
    ativa: true,
    criada_em: '2026-01-01T00:00:00Z',
    nome_exibicao: nome,
    brand_accent: '#0b7077',
    modulos_ativos: [],
    usuarios: 1,
    plano: null,
    mensalidade: null,
    cobrancas_abertas,
    proprietario_verificado: false,
  };
}

describe('empresaTemAcesso', () => {
  it('inadimplente continua entrando', () => {
    // Dever não é motivo para perder acesso aos próprios dados de imediato.
    expect(empresaTemAcesso('INADIMPLENTE')).toBe(true);
    expect(empresaTemAcesso('TESTE')).toBe(true);
    expect(empresaTemAcesso('ATIVA')).toBe(true);
  });

  it('suspensa e cancelada não entram', () => {
    expect(empresaTemAcesso('SUSPENSA')).toBe(false);
    expect(empresaTemAcesso('CANCELADA')).toBe(false);
  });
});

describe('ordenarPorAtencao', () => {
  it('coloca quem precisa de ação no topo', () => {
    const lista = [
      empresa('Ativa', 'ATIVA'),
      empresa('Cancelada', 'CANCELADA'),
      empresa('Inadimplente', 'INADIMPLENTE'),
      empresa('Teste', 'TESTE'),
      empresa('Suspensa', 'SUSPENSA'),
    ];
    expect(ordenarPorAtencao(lista).map((e) => e.nome)).toEqual([
      'Inadimplente',
      'Suspensa',
      'Teste',
      'Ativa',
      'Cancelada',
    ]);
  });

  it('empate desempata por cobranças em aberto', () => {
    const lista = [empresa('Poucas', 'ATIVA', 1), empresa('Muitas', 'ATIVA', 5)];
    expect(ordenarPorAtencao(lista).map((e) => e.nome)).toEqual(['Muitas', 'Poucas']);
  });

  it('depois disso, ordem alfabética', () => {
    const lista = [empresa('Zeta', 'ATIVA'), empresa('Alfa', 'ATIVA')];
    expect(ordenarPorAtencao(lista).map((e) => e.nome)).toEqual(['Alfa', 'Zeta']);
  });

  it('não altera a lista original', () => {
    const lista = [empresa('Ativa', 'ATIVA'), empresa('Inadimplente', 'INADIMPLENTE')];
    ordenarPorAtencao(lista);
    expect(lista[0].nome).toBe('Ativa');
  });
});

describe('proximasSituacoes', () => {
  it('não oferece a situação em que já está', () => {
    for (const atual of ['TESTE', 'ATIVA', 'INADIMPLENTE', 'SUSPENSA'] as Situacao[]) {
      expect(proximasSituacoes(atual)).not.toContain(atual);
    }
  });

  it('cancelada é ponto final', () => {
    expect(proximasSituacoes('CANCELADA')).toEqual([]);
  });

  it('empresa em teste vira ativa, não inadimplente', () => {
    // Quem nunca foi cobrado não pode estar devendo.
    expect(proximasSituacoes('TESTE')).toEqual(['ATIVA', 'CANCELADA']);
  });

  it('suspensa pode ser reativada', () => {
    expect(proximasSituacoes('SUSPENSA')).toContain('ATIVA');
  });
});
