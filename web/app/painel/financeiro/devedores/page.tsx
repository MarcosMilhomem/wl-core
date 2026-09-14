'use client';

/**
 * Quem me deve.
 *
 * O dado sempre existiu — fiado vira lançamento com `pedidoId`, e o pedido carrega o
 * cliente — mas a única tela que mostrava isso era "Financeiro", como um total sem
 * nome: "A receber: R$ 78,00". Pra cobrar alguém é preciso saber quem, e essa tela é
 * o buraco mais visível que sobrou depois da revisão: o dono via o número e não o nome.
 *
 * Cada cliente expande para os lançamentos que compõem a dívida — pode ser mais de uma
 * venda fiada — e quitar a partir daqui evita o vaivém de ir em Financeiro procurar a
 * linha certa no meio de tudo o mais que passou pelo caixa.
 */
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Aviso, TituloPagina, Valor, Vazio } from '../../../../components/base';
import { ErroApi, api } from '../../../../lib/api';
import { dataBr } from '../../../../lib/formato';
import { useEmpresa } from '../../../../lib/theme/EmpresaProvider';

type LancamentoDevedor = {
  id: string;
  descricao: string;
  valor: string;
  data: string;
  pedido_id: string | null;
  pedido_numero: number | null;
};

type Devedor = {
  cliente_id: string;
  cliente_nome: string;
  cliente_telefone: string | null;
  total: string;
  lancamentos: LancamentoDevedor[];
};

export default function Devedores() {
  const { token } = useEmpresa();
  const [devedores, setDevedores] = useState<Devedor[]>([]);
  const [expandido, setExpandido] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    if (!token) return;
    try {
      setDevedores(await api<Devedor[]>('/financeiro/devedores', { token }));
      setErro(null);
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function quitar(lancamentoId: string) {
    setErro(null);
    try {
      await api(`/financeiro/lancamentos/${lancamentoId}/pago`, {
        metodo: 'PUT',
        token,
        busca: { pago: true },
      });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível quitar.');
    }
  }

  const totalGeral = devedores.reduce((soma, d) => soma + Number(d.total), 0);

  return (
    <>
      <TituloPagina
        titulo="Quem me deve"
        acao={
          <Link className="botao secundario" href="/painel/financeiro">
            Voltar ao financeiro
          </Link>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}

      {carregando ? (
        <div className="carregando">Carregando…</div>
      ) : devedores.length === 0 ? (
        <Vazio mensagem="Ninguém devendo no momento. Toda venda fiada já foi quitada." />
      ) : (
        <>
          <p className="caption" style={{ marginBottom: 'var(--space-4)' }}>
            {devedores.length === 1 ? '1 cliente devendo' : `${devedores.length} clientes devendo`}{' '}
            — total <Valor valor={totalGeral} tom="saida" />
          </p>

          <div className="lista-devedores">
            {devedores.map((d) => {
              const aberto = expandido === d.cliente_id;
              return (
                <section key={d.cliente_id} className="card devedor-card">
                  <button
                    type="button"
                    className="devedor-cabecalho"
                    onClick={() => setExpandido(aberto ? null : d.cliente_id)}
                    aria-expanded={aberto}
                  >
                    <div>
                      <div className="body" style={{ fontWeight: 600 }}>
                        {d.cliente_nome}
                      </div>
                      {d.cliente_telefone ? (
                        <div className="caption">{d.cliente_telefone}</div>
                      ) : null}
                    </div>
                    <div className="devedor-total">
                      <Valor valor={d.total} tom="saida" />
                      <span className="caption">
                        {d.lancamentos.length === 1
                          ? '1 venda'
                          : `${d.lancamentos.length} vendas`}
                      </span>
                    </div>
                  </button>

                  {aberto ? (
                    <table className="tabela devedor-detalhe">
                      <thead>
                        <tr>
                          <th>Venda</th>
                          <th>Data</th>
                          <th className="num">Valor</th>
                          <th className="acoes-col" />
                        </tr>
                      </thead>
                      <tbody>
                        {d.lancamentos.map((l) => (
                          <tr key={l.id}>
                            <td>
                              {l.pedido_numero ? `Venda ${l.pedido_numero}` : l.descricao}
                            </td>
                            <td className="caption">{dataBr(l.data)}</td>
                            <td className="num">
                              <Valor valor={l.valor} tom="saida" />
                            </td>
                            <td className="acoes-col">
                              <button
                                type="button"
                                className="acao-linha"
                                onClick={() => void quitar(l.id)}
                              >
                                Recebi
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  ) : null}
                </section>
              );
            })}
          </div>
        </>
      )}
    </>
  );
}
