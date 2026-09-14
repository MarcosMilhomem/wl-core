'use client';

/** Financeiro: lançamentos do período, quebra por categoria e recorrência. */
import { useCallback, useEffect, useState } from 'react';
import { GraficoCategorias, type LinhaCategoria } from '../../../components/GraficoCategorias';
import { Aviso, Badge, Botao, Indicador, TituloPagina, Valor, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { brl, dataBr, hojeIso, mesAtual } from '../../../lib/formato';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';
import { NovoLancamento } from './NovoLancamento';

type Lancamento = {
  id: string;
  descricao: string;
  valor: string;
  tipo: 'RECEITA' | 'DESPESA';
  data: string;
  pago: boolean;
  frequencia: string | null;
  recorrencia_origem_id: string | null;
  pedido_id: string | null;
};

type Resumo = {
  receitas: string;
  despesas: string;
  saldo: string;
  a_receber: string;
  a_pagar: string;
  por_categoria: LinhaCategoria[];
};

export default function Financeiro() {
  const { token } = useEmpresa();
  const [periodo, setPeriodo] = useState(mesAtual());
  const [resumo, setResumo] = useState<Resumo | null>(null);
  const [lancamentos, setLancamentos] = useState<Lancamento[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [lancando, setLancando] = useState(false);

  const carregar = useCallback(async () => {
    if (!token) return;
    setCarregando(true);
    setErro(null);
    try {
      const [r, l] = await Promise.all([
        api<Resumo>('/financeiro/resumo', { token, busca: periodo }),
        api<Lancamento[]>('/financeiro/lancamentos', { token, busca: periodo }),
      ]);
      setResumo(r);
      setLancamentos(l);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token, periodo]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  /** Quitar é o outro lado do fiado: sem isto, a dívida do cliente nunca fecha. */
  async function alternarPago(l: Lancamento) {
    setErro(null);
    try {
      await api(`/financeiro/lancamentos/${l.id}/pago`, {
        metodo: 'PUT',
        token,
        // `pago` é query na API, não corpo — o backend declara `pago: bool` solto.
        busca: { pago: !l.pago },
      });
      await carregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível atualizar.');
    }
  }

  async function excluir(l: Lancamento) {
    // Lançamento que veio de venda tem contrapartida no pedido: apagar só o lado do
    // caixa deixaria a venda sem receita. O caminho certo é cancelar a venda.
    if (l.pedido_id) {
      setErro('Este lançamento veio de uma venda. Para desfazer, cancele a venda no PDV.');
      return;
    }
    if (!window.confirm(`Excluir “${l.descricao}”? Isso não pode ser desfeito.`)) return;
    setErro(null);
    try {
      await api(`/financeiro/lancamentos/${l.id}`, { metodo: 'DELETE', token });
      await carregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível excluir.');
    }
  }

  return (
    <>
      <TituloPagina
        titulo="Financeiro"
        acao={
          <div className="filtro-periodo">
            <input
              className="campo"
              type="date"
              value={periodo.inicio}
              onChange={(e) => setPeriodo({ ...periodo, inicio: e.target.value })}
            />
            <span className="caption">até</span>
            <input
              className="campo"
              type="date"
              value={periodo.fim}
              onChange={(e) => setPeriodo({ ...periodo, fim: e.target.value })}
            />
            <Botao onClick={() => setLancando(true)}>Novo lançamento</Botao>
          </div>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}

      {resumo ? (
        <section className="grade-indicadores">
          <Indicador rotulo="Receitas" valor={brl(resumo.receitas)} tom="positivo" />
          <Indicador rotulo="Despesas" valor={brl(resumo.despesas)} tom="negativo" />
          <Indicador
            rotulo="Saldo"
            valor={brl(resumo.saldo)}
            tom={Number(resumo.saldo) >= 0 ? 'positivo' : 'negativo'}
          />
          <Indicador
            rotulo="A receber"
            valor={brl(resumo.a_receber)}
            detalhe="ver quem deve →"
            href="/painel/financeiro/devedores"
          />
          <Indicador rotulo="A pagar" valor={brl(resumo.a_pagar)} />
        </section>
      ) : null}

      <div className="grade-dupla">
        {resumo ? <GraficoCategorias linhas={resumo.por_categoria} titulo="Por categoria" /> : null}

        <section className="card">
          <div className="rotulo">Lançamentos</div>
          {carregando ? (
            <div className="carregando">Carregando…</div>
          ) : lancamentos.length === 0 ? (
            <Vazio
              mensagem="Nenhum lançamento neste período."
              acao={
                <Botao variante="secundario" onClick={() => setLancando(true)}>
                  Lançar o primeiro
                </Botao>
              }
            />
          ) : (
            <table className="tabela">
              <thead>
                <tr>
                  <th>Descrição</th>
                  <th>Data</th>
                  <th className="num">Valor</th>
                  <th className="acoes-col" />
                </tr>
              </thead>
              <tbody>
                {lancamentos.map((l) => (
                  <tr key={l.id}>
                    <td>
                      {l.descricao}{' '}
                      {l.frequencia ? <Badge estado="recorrente">RECORRENTE</Badge> : null}
                      {!l.pago ? <Badge estado="vencido">EM ABERTO</Badge> : null}
                    </td>
                    <td className="caption">{dataBr(l.data)}</td>
                    <td className="num">
                      <Valor valor={l.valor} tom={l.tipo === 'RECEITA' ? 'entrada' : 'saida'} />
                    </td>
                    <td className="acoes-col">
                      <button
                        type="button"
                        className="acao-linha"
                        onClick={() => void alternarPago(l)}
                        title={
                          l.pago
                            ? 'Marcar como em aberto'
                            : l.tipo === 'RECEITA'
                              ? 'Recebi'
                              : 'Paguei'
                        }
                      >
                        {l.pago ? 'Reabrir' : l.tipo === 'RECEITA' ? 'Recebi' : 'Paguei'}
                      </button>
                      <button
                        type="button"
                        className="acao-linha perigo"
                        onClick={() => void excluir(l)}
                        aria-label={`Excluir ${l.descricao}`}
                      >
                        Excluir
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      {lancando ? (
        <NovoLancamento
          hoje={hojeIso()}
          aoFechar={() => setLancando(false)}
          aoCriar={() => {
            setLancando(false);
            void carregar();
          }}
        />
      ) : null}
    </>
  );
}
