'use client';

/**
 * Emissão de documento a partir de uma venda já fechada.
 *
 * A tela de documentos listava e só. Havia `POST /documentos/de-pedido/{id}` desde a
 * Fase 3 e nenhum botão que o chamasse: na prática o módulo era um arquivo morto que
 * só enchia por acidente. O caminho de menos toques é este — escolher a venda e
 * emitir — porque os itens já estão congelados no pedido e não precisam ser digitados
 * de novo.
 *
 * Venda cancelada não aparece na lista: o backend recusa com 409 e mostrar a opção
 * seria oferecer um caminho que termina em erro.
 */
import { useEffect, useState } from 'react';
import { Aviso, Botao, Campo, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { brl, dataBr } from '../../../lib/formato';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type Venda = {
  id: string;
  numero: number;
  total: string;
  status: string;
  criado_em: string;
  cliente_id: string | null;
};

type Tipo = 'RECIBO' | 'ORCAMENTO' | 'ORDEM_SERVICO';

const TIPOS: { valor: Tipo; rotulo: string; explica: string }[] = [
  { valor: 'RECIBO', rotulo: 'Recibo', explica: 'comprova o que já foi pago' },
  { valor: 'ORCAMENTO', rotulo: 'Orçamento', explica: 'proposta, ainda não é venda' },
  { valor: 'ORDEM_SERVICO', rotulo: 'Ordem de serviço', explica: 'o que será executado' },
];

export function EmitirDocumento({
  aoEmitir,
  aoFechar,
}: {
  aoEmitir: (documentoId: string) => void;
  aoFechar: () => void;
}) {
  const { token } = useEmpresa();
  const [vendas, setVendas] = useState<Venda[]>([]);
  const [vendaId, setVendaId] = useState('');
  const [tipo, setTipo] = useState<Tipo>('RECIBO');
  const [titulo, setTitulo] = useState('');
  const [observacao, setObservacao] = useState('');
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (!token) return;
    api<Venda[]>('/vendas/', { token })
      .then((lista) => {
        const emitiveis = lista.filter((v) => v.status !== 'CANCELADO');
        setVendas(emitiveis);
        if (emitiveis.length > 0) setVendaId(emitiveis[0].id);
      })
      .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.'))
      .finally(() => setCarregando(false));
  }, [token]);

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    if (!vendaId) {
      setErro('Escolha a venda que origina o documento.');
      return;
    }

    setEnviando(true);
    try {
      const doc = await api<{ id: string }>(`/documentos/de-pedido/${vendaId}`, {
        metodo: 'POST',
        token,
        corpo: {
          tipo,
          // Vazio vira null: o backend monta um título padrão a partir do pedido.
          titulo: titulo.trim() || null,
          observacao: observacao.trim() || null,
        },
      });
      aoEmitir(doc.id);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível emitir.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="overlay" role="dialog" aria-label="Emitir documento">
      <form className="sheet" onSubmit={submeter}>
        <div className="alca" />
        <div className="sheet-topo">
          <h2 className="subtitulo">Emitir documento</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        {carregando ? (
          <div className="carregando">Carregando vendas…</div>
        ) : vendas.length === 0 ? (
          <Vazio mensagem="Nenhuma venda fechada ainda. O documento nasce de uma venda." />
        ) : (
          <>
            <label className="campo-bloco">
              <span className="rotulo">Venda de origem</span>
              <select
                className="campo"
                value={vendaId}
                onChange={(e) => setVendaId(e.target.value)}
              >
                {vendas.map((v) => (
                  <option key={v.id} value={v.id}>
                    Venda {v.numero} — {brl(v.total)} — {dataBr(v.criado_em)}
                  </option>
                ))}
              </select>
            </label>

            <span className="rotulo">Tipo</span>
            <div className="chips">
              {TIPOS.map((t) => (
                <button
                  key={t.valor}
                  type="button"
                  className={`chip ${tipo === t.valor ? 'selecionado' : ''}`}
                  onClick={() => setTipo(t.valor)}
                >
                  {t.rotulo}
                </button>
              ))}
            </div>
            <p className="caption">{TIPOS.find((t) => t.valor === tipo)?.explica}</p>

            <Campo
              rotulo="Título (opcional)"
              placeholder="usa o padrão da venda"
              valor={titulo}
              aoMudar={setTitulo}
            />
            <Campo
              rotulo="Observação (opcional)"
              placeholder="aparece no rodapé do documento"
              valor={observacao}
              aoMudar={setObservacao}
            />

            {erro ? <Aviso>{erro}</Aviso> : null}

            <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
              {enviando ? 'Emitindo…' : 'Emitir'}
            </Botao>
          </>
        )}

        {erro && vendas.length === 0 ? <Aviso>{erro}</Aviso> : null}
      </form>
    </div>
  );
}
