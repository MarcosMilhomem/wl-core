'use client';

/** Documentos emitidos, com estado da assinatura e atalho de compartilhamento. */
import { useCallback, useEffect, useState } from 'react';
import { Aviso, Badge, Botao, TituloPagina, Valor, Vazio } from '../../../components/base';
import { API_URL, ErroApi, api } from '../../../lib/api';
import { dataBr } from '../../../lib/formato';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';
import { EmitirDocumento } from './EmitirDocumento';

type Documento = {
  id: string;
  tipo: 'ORCAMENTO' | 'RECIBO' | 'ORDEM_SERVICO';
  numero: number;
  titulo: string;
  conteudo: { total?: string; cliente?: { nome?: string } | null };
  criado_em: string;
  assinatura: { assinado: boolean; codigo: string | null };
};

const ROTULOS: Record<Documento['tipo'], string> = {
  ORCAMENTO: 'Orçamento',
  RECIBO: 'Recibo',
  ORDEM_SERVICO: 'OS',
};

export default function Documentos() {
  const { token } = useEmpresa();
  const [documentos, setDocumentos] = useState<Documento[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [emitindo, setEmitindo] = useState(false);

  const carregar = useCallback(async () => {
    if (!token) return;
    try {
      setDocumentos(await api<Documento[]>('/documentos/', { token }));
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

  /** Assinar exige conta verificada — quem verifica é o fornecedor, pelo painel da
   * plataforma. A recusa do backend já explica isso; aqui só a repassamos. */
  async function assinar(documentoId: string) {
    setErro(null);
    try {
      await api(`/documentos/${documentoId}/assinar`, { metodo: 'POST', token });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível assinar.');
    }
  }

  return (
    <>
      <TituloPagina
        titulo="Documentos"
        acao={<Botao onClick={() => setEmitindo(true)}>Emitir documento</Botao>}
      />
      {erro ? <Aviso>{erro}</Aviso> : null}

      <section className="card">
        {carregando ? (
          <div className="carregando">Carregando…</div>
        ) : documentos.length === 0 ? (
          <Vazio
            mensagem="Nenhum documento emitido ainda."
            acao={
              <Botao variante="secundario" onClick={() => setEmitindo(true)}>
                Emitir o primeiro
              </Botao>
            }
          />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Documento</th>
                <th>Cliente</th>
                <th>Emissão</th>
                <th>Assinatura</th>
                <th className="num">Total</th>
              </tr>
            </thead>
            <tbody>
              {documentos.map((d) => (
                <tr key={d.id}>
                  <td>
                    <a
                      className="link"
                      href={`${API_URL}/documentos/${d.id}/html`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {ROTULOS[d.tipo]} nº {d.numero}
                    </a>
                    <div className="caption">{d.titulo}</div>
                  </td>
                  <td>{d.conteudo?.cliente?.nome ?? '—'}</td>
                  <td className="caption">{dataBr(d.criado_em)}</td>
                  <td>
                    {d.assinatura.assinado ? (
                      <Badge estado="pago" codigo>
                        {d.assinatura.codigo}
                      </Badge>
                    ) : (
                      <span className="caption">Não assinado</span>
                    )}
                  </td>
                  <td className="num">
                    <Valor valor={d.conteudo?.total ?? 0} />
                  </td>
                  <td className="acoes-col">
                    <a
                      className="acao-linha"
                      href={`${API_URL}/documentos/${d.id}/pdf`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      PDF
                    </a>
                    {d.assinatura.assinado ? null : (
                      <button
                        type="button"
                        className="acao-linha"
                        onClick={() => void assinar(d.id)}
                      >
                        Assinar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {emitindo ? (
        <EmitirDocumento
          aoFechar={() => setEmitindo(false)}
          aoEmitir={async () => {
            setEmitindo(false);
            await carregar();
          }}
        />
      ) : null}
    </>
  );
}
