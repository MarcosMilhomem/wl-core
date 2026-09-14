'use client';

/** Panorama do parque: quantas empresas, em que situação, quanto está contratado. */
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { Aviso, Badge, Indicador, TituloPagina, Vazio } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import { brl, dataBr } from '../../lib/formato';
import {
  type EmpresaPlataforma,
  type Panorama,
  ROTULO_SITUACAO,
  TOM_SITUACAO,
  ordenarPorAtencao,
} from '../../lib/plataforma';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

export default function PanoramaPagina() {
  const { token } = useEmpresa();
  const [panorama, setPanorama] = useState<Panorama | null>(null);
  const [empresas, setEmpresas] = useState<EmpresaPlataforma[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    if (!token) return;
    Promise.all([
      api<Panorama>('/plataforma/panorama', { token }),
      api<EmpresaPlataforma[]>('/plataforma/empresas', { token }),
    ])
      .then(([p, e]) => {
        setPanorama(p);
        setEmpresas(e);
      })
      .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.'))
      .finally(() => setCarregando(false));
  }, [token]);

  if (carregando) return <div className="carregando">Carregando…</div>;

  // Só o que pede ação: inadimplente e suspensa primeiro.
  const atencao = ordenarPorAtencao(empresas).filter(
    (e) => e.situacao === 'INADIMPLENTE' || e.situacao === 'SUSPENSA',
  );

  return (
    <>
      <TituloPagina titulo="Panorama" />
      {erro ? <Aviso>{erro}</Aviso> : null}

      {panorama ? (
        <>
          <section className="grade-indicadores">
            <Indicador rotulo="Empresas" valor={String(panorama.empresas)} />
            <Indicador rotulo="Ativas" valor={String(panorama.ativas)} tom="positivo" />
            <Indicador rotulo="Em teste" valor={String(panorama.em_teste)} />
            <Indicador
              rotulo="Inadimplentes"
              valor={String(panorama.inadimplentes)}
              tom={panorama.inadimplentes > 0 ? 'negativo' : 'neutro'}
            />
          </section>

          <section className="grade-indicadores">
            <Indicador
              rotulo="Receita mensal contratada"
              valor={brl(panorama.receita_mensal_contratada)}
              tom="positivo"
              detalhe="Soma das mensalidades de empresas ativas"
            />
            <Indicador
              rotulo="Em aberto"
              valor={brl(panorama.valor_em_aberto)}
              tom={Number(panorama.valor_em_aberto) > 0 ? 'negativo' : 'neutro'}
              detalhe={`${panorama.cobrancas_abertas} cobrança(s)`}
            />
            <Indicador rotulo="Suspensas" valor={String(panorama.suspensas)} />
          </section>
        </>
      ) : null}

      <section className="card">
        <div className="rotulo">Precisa de atenção</div>
        {atencao.length === 0 ? (
          <Vazio mensagem="Nenhuma empresa inadimplente ou suspensa." />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Empresa</th>
                <th>Situação</th>
                <th>Plano</th>
                <th className="num">Em aberto</th>
                <th className="num">Desde</th>
              </tr>
            </thead>
            <tbody>
              {atencao.map((e) => (
                <tr key={e.id}>
                  <td>
                    <Link className="link" href={`/plataforma/empresas/${e.id}`}>
                      {e.nome}
                    </Link>
                  </td>
                  <td>
                    <Badge estado={TOM_SITUACAO[e.situacao]}>
                      {ROTULO_SITUACAO[e.situacao].toUpperCase()}
                    </Badge>
                  </td>
                  <td className="caption">{e.plano ?? '—'}</td>
                  <td className="num valor">{e.cobrancas_abertas}</td>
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
