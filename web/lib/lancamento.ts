/**
 * Payload de lançamento financeiro — a despesa que não vem de venda.
 *
 * Por que existe: até aqui o financeiro só enxergava o que o PDV empurrava. Aluguel,
 * energia, fornecedor, retirada do dono — nada disso tinha caminho pela interface, e um
 * "financeiro" que só soma receita não fecha caixa nenhum. O `POST /financeiro/lancamentos`
 * já existia desde a Fase 3; o que faltava era tela.
 *
 * Separado do formulário pelo motivo de sempre neste projeto: payload que não bate com
 * `LancamentoIn` do backend só aparece depois de digitar tudo e apertar salvar.
 */
import { moedaParaApi } from './numero';

export type TipoLancamento = 'RECEITA' | 'DESPESA';
export type Frequencia = 'SEMANAL' | 'QUINZENAL' | 'MENSAL' | 'ANUAL';

export const FREQUENCIAS: { valor: Frequencia; rotulo: string }[] = [
  { valor: 'SEMANAL', rotulo: 'Toda semana' },
  { valor: 'QUINZENAL', rotulo: 'A cada quinze dias' },
  { valor: 'MENSAL', rotulo: 'Todo mês' },
  { valor: 'ANUAL', rotulo: 'Todo ano' },
];

export type CamposLancamento = {
  descricao: string;
  valor: string;
  tipo: TipoLancamento;
  data: string;
  categoriaId: string;
  pago: boolean;
  /** Vazio = lançamento avulso. Preenchido = vira molde das próximas ocorrências. */
  frequencia: Frequencia | '';
  recorrenciaAte: string;
};

export type ProblemaLancamento = { campo: string; mensagem: string };

export function camposVazios(hoje: string): CamposLancamento {
  return {
    descricao: '',
    valor: '',
    tipo: 'DESPESA',
    data: hoje,
    categoriaId: '',
    pago: true,
    frequencia: '',
    recorrenciaAte: '',
  };
}

export function validarLancamento(c: CamposLancamento): ProblemaLancamento[] {
  const problemas: ProblemaLancamento[] = [];
  if (!c.descricao.trim()) {
    problemas.push({ campo: 'descricao', mensagem: 'Descreva o lançamento.' });
  }
  if (!c.valor.trim() || Number(moedaParaApi(c.valor)) <= 0) {
    // O backend exige `gt=0`; recusar aqui evita a viagem só para levar 422.
    problemas.push({ campo: 'valor', mensagem: 'O valor precisa ser maior que zero.' });
  }
  if (!c.data) {
    problemas.push({ campo: 'data', mensagem: 'Informe a data.' });
  }
  // Espelha `_fim_exige_recorrencia` do schema: fim sem frequência não quer dizer nada.
  if (c.recorrenciaAte && !c.frequencia) {
    problemas.push({
      campo: 'recorrenciaAte',
      mensagem: 'Escolha a frequência antes de definir até quando repete.',
    });
  }
  if (c.recorrenciaAte && c.data && c.recorrenciaAte < c.data) {
    problemas.push({
      campo: 'recorrenciaAte',
      mensagem: 'A repetição não pode terminar antes de começar.',
    });
  }
  return problemas;
}

export function montarPayloadLancamento(c: CamposLancamento): object {
  return {
    descricao: c.descricao.trim(),
    // Ponto decimal sempre, mesmo digitado com vírgula — o Decimal do backend exige.
    valor: moedaParaApi(c.valor),
    tipo: c.tipo,
    data: c.data,
    // String vazia do <select> não é "sem categoria" para o backend: null é.
    categoria_id: c.categoriaId || null,
    pago: c.pago,
    frequencia: c.frequencia || null,
    recorrencia_ate: c.recorrenciaAte || null,
  };
}
