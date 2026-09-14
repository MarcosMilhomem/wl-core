'use client';

/**
 * Fila de pedidos em Kanban.
 *
 * A venda em si acontece no mobile, com o leitor de código de barras — é lá que o
 * operador está, de pé, no balcão. O painel serve para acompanhar a fila de quem está
 * na cozinha e mover os pedidos.
 */
import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Aviso, TituloPagina, Valor, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type Pedido = {
  id: string;
  numero: number;
  total: string;
  status: string;
  itens: { id: string; nome: string; quantidade: string }[];
};

type Quadro = Record<string, Pedido[]>;

const COLUNAS = ['ABERTO', 'EM_PREPARO', 'PRONTO', 'ENTREGUE'] as const;
const TITULOS: Record<string, string> = {
  ABERTO: 'Aberto',
  EM_PREPARO: 'Em preparo',
  PRONTO: 'Pronto',
  ENTREGUE: 'Entregue',
};

/** Mesmas transições do backend; a API recusa o resto de qualquer forma. */
const PROXIMO: Record<string, string | null> = {
  ABERTO: 'EM_PREPARO',
  EM_PREPARO: 'PRONTO',
  PRONTO: 'ENTREGUE',
  ENTREGUE: null,
};

export default function Pdv() {
  const { token } = useEmpresa();
  const [quadro, setQuadro] = useState<Quadro>({});
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    if (!token) return;
    try {
      setQuadro(await api<Quadro>('/vendas/kanban', { token }));
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function mover(pedido: Pedido) {
    const destino = PROXIMO[pedido.status];
    if (!destino || !token) return;
    try {
      await api(`/vendas/${pedido.id}/status`, {
        metodo: 'PUT',
        token,
        corpo: { status: destino },
      });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível mover o pedido.');
    }
  }

  if (carregando) return <div className="carregando">Carregando…</div>;

  return (
    <>
      <TituloPagina
        titulo="Fila de pedidos"
        acao={
          <Link className="botao primario" href="/venda">
            Nova venda
          </Link>
        }
      />
      {erro ? <Aviso>{erro}</Aviso> : null}

      <div className="kanban">
        {COLUNAS.map((coluna) => {
          const pedidos = quadro[coluna] ?? [];
          return (
            <section key={coluna} className="kanban-coluna">
              <div className="rotulo">
                {TITULOS[coluna]} ({pedidos.length})
              </div>
              {pedidos.length === 0 ? (
                <Vazio mensagem="Vazio" />
              ) : (
                pedidos.map((p) => (
                  <article key={p.id} className="card kanban-card">
                    <div className="kanban-topo">
                      <strong>Nº {p.numero}</strong>
                      <Valor valor={p.total} />
                    </div>
                    <ul className="kanban-itens">
                      {p.itens.map((i) => (
                        <li key={i.id} className="caption">
                          {Number(i.quantidade)}× {i.nome}
                        </li>
                      ))}
                    </ul>
                    {PROXIMO[p.status] ? (
                      <button type="button" className="botao secundario" onClick={() => mover(p)}>
                        Mover para {TITULOS[PROXIMO[p.status]!]}
                      </button>
                    ) : null}
                  </article>
                ))
              )}
            </section>
          );
        })}
      </div>
    </>
  );
}
