'use client';

/**
 * Folha de pagamento: como o cliente vai pagar.
 *
 * Aceita mais de uma forma na mesma venda (metade no Pix, metade em dinheiro) porque a
 * API aceita — e porque é o que acontece no balcão. Fiado exige cliente, espelhando a
 * validação do backend: dívida sem devedor não é fiado.
 */
import { useEffect, useMemo, useState } from 'react';
import { Aviso, Botao } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import {
  FORMAS,
  type FormaPagamento,
  type ItemCarrinho,
  type Pagamento,
  deCentavos,
  exigeCliente,
  falta,
  totalPago,
  validar,
} from '../../lib/carrinho';
import { brl } from '../../lib/formato';
import { centavosParaTextoBr, paraCentavosBr } from '../../lib/numero';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

type Cliente = { id: string; nome: string };

export function Pagamentos({
  totalCentavos,
  subtotalCentavos,
  carrinho,
  aoConfirmar,
  aoFechar,
}: {
  totalCentavos: number;
  subtotalCentavos: number;
  carrinho: ItemCarrinho[];
  aoConfirmar: (pagamentos: Pagamento[], clienteId: string | null) => Promise<void>;
  aoFechar: () => void;
}) {
  const { token } = useEmpresa();
  const [pagamentos, setPagamentos] = useState<Pagamento[]>([]);
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [clienteId, setClienteId] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const restante = falta(carrinho, pagamentos);
  const precisaCliente = exigeCliente(pagamentos);

  useEffect(() => {
    if (!token || !precisaCliente || clientes.length > 0) return;
    api<Cliente[]>('/catalogo/clientes', { token })
      .then(setClientes)
      .catch(() => setClientes([]));
  }, [token, precisaCliente, clientes.length]);

  /** Uma forma escolhida leva o que ainda falta — o caso comum é pagar tudo de uma vez. */
  function escolher(forma: FormaPagamento) {
    if (restante <= 0) return;
    setPagamentos((atual) => [...atual, { forma, valorCentavos: restante }]);
    setErro(null);
  }

  function ajustar(indice: number, texto: string) {
    // paraCentavosBr (não paraCentavos puro) porque este campo é reformatado a cada
    // tecla: a partir de R$ 1.000,00 o valor exibido já tem ponto de milhar, e o
    // parser precisa saber que aquele ponto não é decimal.
    const centavos = paraCentavosBr(texto);
    setPagamentos((atual) =>
      atual.map((p, i) => (i === indice ? { ...p, valorCentavos: centavos } : p)),
    );
  }

  const problemas = useMemo(
    () => validar(carrinho, pagamentos, clienteId),
    [carrinho, pagamentos, clienteId],
  );

  async function confirmar() {
    setErro(null);
    setEnviando(true);
    try {
      await aoConfirmar(pagamentos, clienteId);
    } catch (falha) {
      setErro(
        falha instanceof ErroApi
          ? falha.detalhe
          : falha instanceof Error
            ? falha.message
            : 'Não foi possível fechar a venda.',
      );
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="overlay" role="dialog" aria-label="Pagamento">
      <div className="sheet">
        <div className="alca" />

        <div className="sheet-topo">
          <h2 className="subtitulo">Pagamento</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        <div className="resumo-pagamento">
          <div>
            <span className="rotulo">Total</span>
            <span className="display">{brl(deCentavos(totalCentavos))}</span>
          </div>
          <div>
            <span className="rotulo">{restante >= 0 ? 'Falta' : 'Excedeu'}</span>
            <span className={`valor ${restante === 0 ? 'entrada' : 'saida'}`}>
              {brl(deCentavos(Math.abs(restante)))}
            </span>
          </div>
        </div>

        <div className="rotulo">Formas de pagamento</div>
        <div className="chips">
          {FORMAS.map((f) => (
            <button
              key={f.valor}
              type="button"
              className="chip"
              disabled={restante <= 0}
              onClick={() => escolher(f.valor)}
            >
              {f.rotulo}
            </button>
          ))}
        </div>

        {pagamentos.length > 0 ? (
          <div className="lista-pagamentos">
            {pagamentos.map((p, i) => (
              <div key={`${p.forma}-${i}`} className="linha-pagamento">
                <span>{FORMAS.find((f) => f.valor === p.forma)?.rotulo ?? p.forma}</span>
                <input
                  className="campo valor-editavel"
                  inputMode="decimal"
                  value={centavosParaTextoBr(p.valorCentavos)}
                  onChange={(e) => ajustar(i, e.target.value)}
                  aria-label={`Valor em ${p.forma}`}
                />
                <button
                  type="button"
                  className="remover"
                  onClick={() => setPagamentos((a) => a.filter((_, j) => j !== i))}
                  aria-label="Remover forma de pagamento"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        ) : null}

        {precisaCliente ? (
          <label className="campo-bloco">
            <span className="rotulo">Cliente (obrigatório no fiado)</span>
            <select
              className="campo"
              value={clienteId ?? ''}
              onChange={(e) => setClienteId(e.target.value || null)}
            >
              <option value="">Selecione…</option>
              {clientes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nome}
                </option>
              ))}
            </select>
            {clientes.length === 0 ? (
              <span className="caption">
                Nenhum cliente cadastrado. Cadastre no catálogo para vender fiado.
              </span>
            ) : null}
          </label>
        ) : null}

        {erro ? <Aviso>{erro}</Aviso> : null}
        {!erro && problemas.length > 0 && pagamentos.length > 0 ? (
          <p className="caption">{problemas[0].mensagem}</p>
        ) : null}

        <Botao
          variante="confirmar"
          onClick={confirmar}
          desabilitado={problemas.length > 0 || enviando}
          style={{ width: '100%' }}
        >
          {enviando ? 'Fechando…' : `Confirmar ${brl(deCentavos(totalPago(pagamentos)))}`}
        </Botao>
      </div>
    </div>
  );
}
