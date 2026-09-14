'use client';

/** Auditoria: toda ação administrativa sobre a empresa de um cliente. */
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { Aviso, TituloPagina, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { dataBr } from '../../../lib/formato';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type Log = {
  id: string;
  acao: string;
  tenant_id: string | null;
  empresa: string | null;
  autor: string | null;
  detalhe: Record<string, unknown> | null;
  criado_em: string;
};

const ROTULO_ACAO: Record<string, string> = {
  EMPRESA_CRIADA: 'Empresa criada',
  EMPRESA_SITUACAO_ALTERADA: 'Situação alterada',
  MODULO_ALTERADO: 'Módulo alterado',
  MARCA_ALTERADA: 'Marca alterada',
  PLANO_ALTERADO: 'Plano alterado',
  COBRANCA_GERADA: 'Cobrança gerada',
  COBRANCA_BAIXADA: 'Cobrança baixada',
  USUARIO_VINCULADO: 'Usuário vinculado',
};

export default function Logs() {
  const { token } = useEmpresa();
  const [logs, setLogs] = useState<Log[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    if (!token) return;
    api<Log[]>('/plataforma/logs', { token, busca: { limite: 200 } })
      .then(setLogs)
      .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.'))
      .finally(() => setCarregando(false));
  }, [token]);

  if (carregando) return <div className="carregando">Carregando…</div>;

  return (
    <>
      <TituloPagina titulo="Auditoria" />
      {erro ? <Aviso>{erro}</Aviso> : null}

      <section className="card">
        <p className="caption">
          Ação administrativa sobre a conta de um cliente, sem rastro, é o tipo de coisa
          que só se descobre quando alguém reclama. Tudo o que o painel faz fica aqui.
        </p>

        {logs.length === 0 ? (
          <Vazio mensagem="Nenhuma ação registrada ainda." />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Ação</th>
                <th>Empresa</th>
                <th>Detalhe</th>
                <th>Quem</th>
                <th className="num">Quando</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td>{ROTULO_ACAO[l.acao] ?? l.acao}</td>
                  <td>
                    {l.tenant_id ? (
                      <Link className="link" href={`/plataforma/empresas/${l.tenant_id}`}>
                        {l.empresa ?? l.tenant_id}
                      </Link>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="caption mono">{l.detalhe ? JSON.stringify(l.detalhe) : '—'}</td>
                  <td className="caption">{l.autor ?? '—'}</td>
                  <td className="num caption">{dataBr(l.criado_em)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
