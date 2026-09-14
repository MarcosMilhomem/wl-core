'use client';

/**
 * Entrada e baixa de estoque.
 *
 * O buraco que isto fecha era o mais fatal dos que sobraram: o saldo só sabia descer.
 * Cada venda tirava do estoque e nada nunca devolvia — chegou mercadoria do fornecedor,
 * não havia onde registrar. Em uma semana de uso todo produto zerava e o PDV passava a
 * recusar venda por "estoque insuficiente", com o depósito cheio.
 *
 * O motivo é obrigatório porque o backend exige (`AjusteEstoqueIn.motivo`), e exige pelo
 * motivo certo: um saldo que muda sem explicação é um saldo em que ninguém confia. Os
 * motivos sugeridos cobrem o que de fato acontece no balcão; o campo aceita qualquer
 * texto porque a lista nunca cobre tudo.
 */
import { useState } from 'react';
import { Aviso, Botao, Campo } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { quantidade } from '../../../lib/formato';
import { formatarQuantidadeAoSair, quantidadeParaApi } from '../../../lib/numero';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type Direcao = 'entrada' | 'baixa';

const MOTIVOS: Record<Direcao, string[]> = {
  entrada: ['Compra de fornecedor', 'Devolução de cliente', 'Correção de inventário'],
  baixa: ['Perda ou quebra', 'Vencimento', 'Consumo interno', 'Correção de inventário'],
};

export function AjusteEstoque({
  produto,
  aoAjustar,
  aoFechar,
}: {
  produto: { id: string; nome: string; estoque_atual: string };
  aoAjustar: () => void;
  aoFechar: () => void;
}) {
  const { token } = useEmpresa();
  const [direcao, setDirecao] = useState<Direcao>('entrada');
  const [qtd, setQtd] = useState('');
  const [motivo, setMotivo] = useState(MOTIVOS.entrada[0]);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const numero = Number(quantidadeParaApi(qtd || '0'));
  const saldoAtual = Number(produto.estoque_atual);
  const saldoFinal = direcao === 'entrada' ? saldoAtual + numero : saldoAtual - numero;

  function trocarDirecao(nova: Direcao) {
    setDirecao(nova);
    // O motivo anterior pode não fazer sentido no outro sentido ("perda" numa entrada).
    if (!MOTIVOS[nova].includes(motivo)) setMotivo(MOTIVOS[nova][0]);
  }

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    if (numero <= 0) {
      setErro('Informe uma quantidade maior que zero.');
      return;
    }
    if (!motivo.trim()) {
      setErro('Diga o motivo do ajuste.');
      return;
    }
    // O backend recusa saldo negativo com 409; avisar aqui evita a viagem e diz
    // exatamente quanto falta.
    if (saldoFinal < 0) {
      setErro(
        `Não dá para baixar ${quantidade(numero)}: há só ${quantidade(saldoAtual)} em estoque.`,
      );
      return;
    }

    setEnviando(true);
    try {
      await api(`/catalogo/produtos/${produto.id}/estoque`, {
        metodo: 'POST',
        token,
        corpo: {
          // A API recebe um delta com sinal: positivo entra, negativo sai.
          quantidade: direcao === 'entrada' ? String(numero) : String(-numero),
          motivo: motivo.trim(),
        },
      });
      aoAjustar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível ajustar o estoque.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="overlay" role="dialog" aria-label="Ajustar estoque">
      <form className="sheet" onSubmit={submeter}>
        <div className="alca" />
        <div className="sheet-topo">
          <h2 className="subtitulo">Estoque de {produto.nome}</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        <div className="alternador" role="radiogroup" aria-label="Sentido do ajuste">
          {(['entrada', 'baixa'] as Direcao[]).map((d) => (
            <button
              key={d}
              type="button"
              role="radio"
              aria-checked={direcao === d}
              className={`alternador-opcao ${
                direcao === d ? `ativo ${d === 'entrada' ? 'receita' : 'despesa'}` : ''
              }`}
              onClick={() => trocarDirecao(d)}
            >
              {d === 'entrada' ? 'Entrada' : 'Baixa'}
            </button>
          ))}
        </div>

        <Campo
          rotulo="Quantidade"
          placeholder="0"
          inputMode="decimal"
          valor={qtd}
          aoMudar={setQtd}
          aoSair={(v) => setQtd(formatarQuantidadeAoSair(v))}
          obrigatorio
        />

        <label className="campo-bloco">
          <span className="rotulo">Motivo</span>
          <select className="campo" value={motivo} onChange={(e) => setMotivo(e.target.value)}>
            {MOTIVOS[direcao].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>

        {/* O que o dono precisa conferir antes de apertar: com quanto o produto fica. */}
        <div className="resumo-pagamento">
          <div>
            <span className="rotulo">Saldo atual</span>
            <span className="valor">{quantidade(saldoAtual)}</span>
          </div>
          <div>
            <span className="rotulo">Fica com</span>
            <span className={`valor ${saldoFinal < 0 ? 'saida' : 'entrada'}`}>
              {quantidade(saldoFinal)}
            </span>
          </div>
        </div>

        {erro ? <Aviso>{erro}</Aviso> : null}

        <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
          {enviando ? 'Registrando…' : 'Registrar movimento'}
        </Botao>
      </form>
    </div>
  );
}
