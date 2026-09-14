'use client';

/** Lista de clientes do fornecedor. Nenhum dado de negócio deles aparece aqui. */
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { Aviso, Badge, TituloPagina, Valor, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { dataBr } from '../../../lib/formato';
import {
  type EmpresaPlataforma,
  NOME_MODULO,
  ROTULO_SITUACAO,
  SITUACOES,
  type Situacao,
  TOM_SITUACAO,
  ordenarPorAtencao,
} from '../../../lib/plataforma';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

export default function Empresas() {
  const { token } = useEmpresa();
  const [empresas, setEmpresas] = useState<EmpresaPlataforma[]>([]);
  const [situacao, setSituacao] = useState<Situacao | ''>('');
  const [busca, setBusca] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    if (!token) return;
    setCarregando(true);
    api<EmpresaPlataforma[]>('/plataforma/empresas', {
      token,
      busca: { situacao: situacao || undefined, busca: busca || undefined },
    })
      .then(setEmpresas)
      .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.'))
      .finally(() => setCarregando(false));
  }, [token, situacao, busca]);

  return (
    <>
      <TituloPagina
        titulo="Empresas"
        acao={
          <div className="filtro-periodo">
            <input
              className="campo"
              placeholder="Buscar por nome"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
            <Link className="botao primario" href="/plataforma/empresas/nova">
              Novo cliente
            </Link>
          </div>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}

      <div className="abas">
        <button
          type="button"
          className={`chip ${situacao === '' ? 'selecionado' : ''}`}
          onClick={() => setSituacao('')}
        >
          Todas ({empresas.length})
        </button>
        {SITUACOES.map((s) => (
          <button
            key={s}
            type="button"
            className={`chip ${situacao === s ? 'selecionado' : ''}`}
            onClick={() => setSituacao(s)}
          >
            {ROTULO_SITUACAO[s]}
          </button>
        ))}
      </div>

      <section className="card">
        {carregando ? (
          <div className="carregando">Carregando…</div>
        ) : empresas.length === 0 ? (
          <Vazio
            mensagem="Nenhuma empresa aqui."
            acao={
              <Link className="botao secundario" href="/plataforma/empresas/nova">
                Cadastrar o primeiro cliente
              </Link>
            }
          />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Empresa</th>
                <th>Situação</th>
                <th>Módulos</th>
                <th>Plano</th>
                <th className="num">Mensalidade</th>
                <th className="num">Cadastro</th>
              </tr>
            </thead>
            <tbody>
              {ordenarPorAtencao(empresas).map((e) => (
                <tr key={e.id}>
                  <td>
                    <Link className="link" href={`/plataforma/empresas/${e.id}`}>
                      {e.nome}
                    </Link>
                    <div className="caption">
                      {e.usuarios} usuário(s)
                      {e.cobrancas_abertas > 0 ? ` · ${e.cobrancas_abertas} em aberto` : ''}
                    </div>
                  </td>
                  <td>
                    <Badge estado={TOM_SITUACAO[e.situacao]}>
                      {ROTULO_SITUACAO[e.situacao].toUpperCase()}
                    </Badge>
                  </td>
                  <td className="caption">
                    {e.modulos_ativos.length === 0
                      ? '—'
                      : e.modulos_ativos.map((m) => NOME_MODULO[m] ?? m).join(', ')}
                  </td>
                  <td className="caption">{e.plano ?? '—'}</td>
                  <td className="num">
                    {e.mensalidade ? <Valor valor={e.mensalidade} /> : <span>—</span>}
                  </td>
                  <td className="num caption">{dataBr(e.criada_em)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
