'use client';

/** Ficha do cliente: situação, módulos, contrato e histórico de ações. */
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import {
  Aviso,
  Badge,
  Botao,
  Indicador,
  Rotulo,
  TituloPagina,
  Valor,
  Vazio,
} from '../../../../components/base';
import { ErroApi, api } from '../../../../lib/api';
import { brl, dataBr, iniciais } from '../../../../lib/formato';
import {
  type EmpresaPlataforma,
  NOME_MODULO,
  ROTULO_SITUACAO,
  type Situacao,
  TODOS_MODULOS,
  TOM_SITUACAO,
  empresaTemAcesso,
  proximasSituacoes,
} from '../../../../lib/plataforma';
import { useEmpresa } from '../../../../lib/theme/EmpresaProvider';

type Cobranca = {
  id: string;
  competencia: string;
  valor: string;
  vencimento: string;
  status: string;
};

type Log = {
  id: string;
  acao: string;
  autor: string | null;
  detalhe: Record<string, unknown> | null;
  criado_em: string;
};

export default function FichaEmpresa() {
  const { token } = useEmpresa();
  const params = useParams();
  const id = String(params?.id ?? '');

  const [empresa, setEmpresa] = useState<EmpresaPlataforma | null>(null);
  const [cobrancas, setCobrancas] = useState<Cobranca[]>([]);
  const [logs, setLogs] = useState<Log[]>([]);
  const [motivo, setMotivo] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    if (!token || !id) return;
    try {
      const [e, c, l] = await Promise.all([
        api<EmpresaPlataforma>(`/plataforma/empresas/${id}`, { token }),
        api<Cobranca[]>('/plataforma/cobrancas', { token, busca: { empresa_id: id } }),
        api<Log[]>('/plataforma/logs', { token, busca: { empresa_id: id, limite: 20 } }),
      ]);
      setEmpresa(e);
      setCobrancas(c);
      setLogs(l);
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token, id]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function mudarSituacao(nova: Situacao) {
    setErro(null);
    try {
      await api(`/plataforma/empresas/${id}/situacao`, {
        metodo: 'PUT',
        token,
        corpo: { situacao: nova, motivo: motivo || null },
      });
      setMotivo('');
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível alterar a situação.');
    }
  }

  async function alternarVerificacao() {
    setErro(null);
    try {
      await api(`/plataforma/empresas/${id}/verificar`, {
        metodo: 'PUT',
        token,
        corpo: { verificado: !empresa?.proprietario_verificado, motivo: motivo || null },
      });
      setMotivo('');
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível alterar a verificação.');
    }
  }

  async function alternarModulo(modulo: string, ativo: boolean) {
    setErro(null);
    try {
      await api(`/plataforma/empresas/${id}/modulos/${modulo}`, {
        metodo: 'PUT',
        token,
        corpo: { ativo },
      });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível alterar o módulo.');
    }
  }

  async function baixar(cobrancaId: string) {
    setErro(null);
    try {
      await api(`/plataforma/cobrancas/${cobrancaId}/baixar`, { metodo: 'POST', token });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível baixar a cobrança.');
    }
  }

  if (carregando) return <div className="carregando">Carregando…</div>;
  if (!empresa) return <Aviso>{erro ?? 'Empresa não encontrada.'}</Aviso>;

  const abertas = cobrancas.filter((c) => c.status !== 'PAGA' && c.status !== 'CANCELADA');

  return (
    <>
      <TituloPagina
        titulo={empresa.nome}
        acao={
          <Link className="botao secundario" href="/plataforma/empresas">
            Voltar
          </Link>
        }
      />
      {erro ? <Aviso>{erro}</Aviso> : null}

      <section className="grade-indicadores">
        <Indicador
          rotulo="Situação"
          valor={ROTULO_SITUACAO[empresa.situacao]}
          detalhe={empresaTemAcesso(empresa.situacao) ? 'Com acesso ao sistema' : 'Sem acesso'}
          tom={empresaTemAcesso(empresa.situacao) ? 'positivo' : 'negativo'}
        />
        <Indicador
          rotulo="Mensalidade"
          valor={empresa.mensalidade ? brl(empresa.mensalidade) : '—'}
          detalhe={empresa.plano ?? 'Sem contrato'}
        />
        <Indicador rotulo="Usuários" valor={String(empresa.usuarios)} />
        <Indicador
          rotulo="Cobranças em aberto"
          valor={String(abertas.length)}
          tom={abertas.length > 0 ? 'negativo' : 'neutro'}
        />
      </section>

      <div className="grade-dupla">
        <section className="card">
          <Rotulo>Marca do cliente</Rotulo>
          <div
            className="previa-cabecalho"
            style={{ background: empresa.brand_accent ?? 'var(--brand-accent)' }}
          >
            <span className="marca-quadro marca-iniciais">
              {iniciais(empresa.nome_exibicao ?? empresa.nome)}
            </span>
            <span className="previa-nome">{empresa.nome_exibicao ?? empresa.nome}</span>
          </div>
          <p className="caption">
            O cliente altera a própria marca em Configurações. Daqui você só a visualiza.
          </p>

          <Rotulo>Módulos</Rotulo>
          <ul className="lista-modulos">
            {TODOS_MODULOS.map((m) => {
              const ativo = empresa.modulos_ativos.includes(m);
              return (
                <li key={m}>
                  <span>{NOME_MODULO[m]}</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={ativo}
                    aria-label={NOME_MODULO[m]}
                    className={`interruptor ${ativo ? 'ligado' : ''}`}
                    onClick={() => alternarModulo(m, !ativo)}
                  >
                    <span className="pino" />
                  </button>
                </li>
              );
            })}
          </ul>
        </section>

        <div>
          <section className="card">
            <Rotulo>Mudar situação</Rotulo>
            <input
              className="campo"
              placeholder="Motivo (fica registrado na auditoria)"
              value={motivo}
              onChange={(e) => setMotivo(e.target.value)}
            />
            <div className="abas" style={{ marginTop: 'var(--space-4)', flexWrap: 'wrap' }}>
              {proximasSituacoes(empresa.situacao).map((s) => (
                <Botao key={s} variante="secundario" onClick={() => mudarSituacao(s)}>
                  {ROTULO_SITUACAO[s]}
                </Botao>
              ))}
              {proximasSituacoes(empresa.situacao).length === 0 ? (
                <p className="caption">Empresa cancelada — sem transições disponíveis.</p>
              ) : null}
            </div>
          </section>

          <section className="card" style={{ marginTop: 'var(--space-5)' }}>
            <Rotulo>Verificação da conta</Rotulo>
            <p className="caption">
              {empresa.proprietario_verificado
                ? 'Conta do proprietário verificada: a empresa pode assinar documentos.'
                : 'Conta não verificada. Enquanto estiver assim, ninguém na empresa consegue assinar documento.'}
            </p>
            <div style={{ marginTop: 'var(--space-4)' }}>
              <Botao
                variante={empresa.proprietario_verificado ? 'secundario' : 'primario'}
                onClick={() => void alternarVerificacao()}
              >
                {empresa.proprietario_verificado ? 'Revogar verificação' : 'Verificar conta'}
              </Botao>
            </div>
          </section>

          <section className="card" style={{ marginTop: 'var(--space-5)' }}>
            <Rotulo>Cobranças</Rotulo>
            {cobrancas.length === 0 ? (
              <Vazio mensagem="Nenhuma cobrança gerada." />
            ) : (
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Competência</th>
                    <th>Vencimento</th>
                    <th className="num">Valor</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {cobrancas.map((c) => (
                    <tr key={c.id}>
                      <td>
                        {c.competencia}{' '}
                        <Badge estado={c.status === 'PAGA' ? 'pago' : 'vencido'}>{c.status}</Badge>
                      </td>
                      <td className="caption">{dataBr(c.vencimento)}</td>
                      <td className="num">
                        <Valor valor={c.valor} />
                      </td>
                      <td className="num">
                        {c.status !== 'PAGA' ? (
                          <button
                            type="button"
                            className="botao secundario"
                            onClick={() => baixar(c.id)}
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
        </div>
      </div>

      <section className="card">
        <Rotulo>Histórico</Rotulo>
        {logs.length === 0 ? (
          <Vazio mensagem="Nenhuma ação registrada." />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Ação</th>
                <th>Detalhe</th>
                <th>Quem</th>
                <th className="num">Quando</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td>{l.acao.replaceAll('_', ' ').toLowerCase()}</td>
                  <td className="caption mono">
                    {l.detalhe ? JSON.stringify(l.detalhe) : '—'}
                  </td>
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
