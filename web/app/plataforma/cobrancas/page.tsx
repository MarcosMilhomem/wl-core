'use client';

/** Faturamento do parque: gerar a competência do mês e dar baixa no que foi pago. */
import { useCallback, useEffect, useState } from 'react';
import { Aviso, Badge, Botao, Indicador, TituloPagina, Valor, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { brl, dataBr } from '../../../lib/formato';
import type { EmpresaPlataforma } from '../../../lib/plataforma';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type Cobranca = {
  id: string;
  tenant_id: string;
  competencia: string;
  valor: string;
  vencimento: string;
  status: 'PENDENTE' | 'PAGA' | 'VENCIDA' | 'CANCELADA';
};

export default function Cobrancas() {
  const { token } = useEmpresa();
  const [cobrancas, setCobrancas] = useState<Cobranca[]>([]);
  const [empresas, setEmpresas] = useState<Record<string, string>>({});
  const [aviso, setAviso] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [ocupado, setOcupado] = useState(false);

  const carregar = useCallback(async () => {
    if (!token) return;
    try {
      const [c, e] = await Promise.all([
        api<Cobranca[]>('/plataforma/cobrancas', { token }),
        api<EmpresaPlataforma[]>('/plataforma/empresas', { token }),
      ]);
      setCobrancas(c);
      setEmpresas(Object.fromEntries(e.map((x) => [x.id, x.nome])));
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function acao(caminho: string, mensagem: (r: never) => string) {
    setOcupado(true);
    setErro(null);
    setAviso(null);
    try {
      const r = await api<never>(caminho, { metodo: 'POST', token });
      setAviso(mensagem(r));
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível executar.');
    } finally {
      setOcupado(false);
    }
  }

  const abertas = cobrancas.filter((c) => c.status === 'PENDENTE' || c.status === 'VENCIDA');
  const total = abertas.reduce((soma, c) => soma + Number(c.valor), 0);

  if (carregando) return <div className="carregando">Carregando…</div>;

  return (
    <>
      <TituloPagina
        titulo="Cobranças"
        acao={
          <div className="filtro-periodo">
            <Botao
              variante="secundario"
              desabilitado={ocupado}
              onClick={() =>
                acao(
                  '/plataforma/cobrancas/gerar',
                  (r: never) =>
                    `Competência ${(r as { competencia: string }).competencia}: ` +
                    `${(r as { geradas: number }).geradas} gerada(s), ` +
                    `${(r as { puladas: number }).puladas} pulada(s).`,
                )
              }
            >
              Gerar mês atual
            </Botao>
            <Botao
              variante="secundario"
              desabilitado={ocupado}
              onClick={() =>
                acao(
                  '/plataforma/cobrancas/marcar-vencidas',
                  (r: never) => `${r as unknown as number} cobrança(s) marcada(s) como vencida(s).`,
                )
              }
            >
              Marcar vencidas
            </Botao>
          </div>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}
      {aviso ? <Aviso tom="info">{aviso}</Aviso> : null}

      <section className="grade-indicadores">
        <Indicador rotulo="Em aberto" valor={brl(total)} tom={total > 0 ? 'negativo' : 'neutro'} />
        <Indicador rotulo="Cobranças abertas" valor={String(abertas.length)} />
        <Indicador
          rotulo="Vencidas"
          valor={String(cobrancas.filter((c) => c.status === 'VENCIDA').length)}
          tom="negativo"
        />
        <Indicador
          rotulo="Pagas"
          valor={String(cobrancas.filter((c) => c.status === 'PAGA').length)}
          tom="positivo"
        />
      </section>

      <section className="card">
        {cobrancas.length === 0 ? (
          <Vazio mensagem="Nenhuma cobrança gerada ainda. Use “Gerar mês atual”." />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Empresa</th>
                <th>Competência</th>
                <th>Vencimento</th>
                <th className="num">Valor</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {cobrancas.map((c) => (
                <tr key={c.id}>
                  <td>{empresas[c.tenant_id] ?? '—'}</td>
                  <td>
                    {c.competencia}{' '}
                    <Badge
                      estado={
                        c.status === 'PAGA'
                          ? 'pago'
                          : c.status === 'VENCIDA'
                            ? 'vencido'
                            : 'recorrente'
                      }
                    >
                      {c.status}
                    </Badge>
                  </td>
                  <td className="caption">{dataBr(c.vencimento)}</td>
                  <td className="num">
                    <Valor valor={c.valor} />
                  </td>
                  <td className="num">
                    {c.status !== 'PAGA' && c.status !== 'CANCELADA' ? (
                      <button
                        type="button"
                        className="botao secundario"
                        disabled={ocupado}
                        onClick={() =>
                          acao(`/plataforma/cobrancas/${c.id}/baixar`, () => 'Baixa registrada.')
                        }
                      >
                        Dar baixa
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <p className="caption">
        A baixa é manual: o Pix é conferido fora do sistema. Integração com provedor de
        pagamento é trabalho separado.
      </p>
    </>
  );
}
