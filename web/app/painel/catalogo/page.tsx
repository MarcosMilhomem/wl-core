'use client';

/**
 * Catálogo: produtos com estoque, serviços e clientes.
 *
 * Sem cadastro aqui, a tela de venda não tem o que buscar — o fluxo de ponta a ponta
 * (catálogo → PDV → financeiro) depende desta tela ter, de fato, um botão "novo".
 */
import { useCallback, useEffect, useState } from 'react';
import { Aviso, Badge, Botao, TituloPagina, Valor, Vazio } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { quantidade } from '../../../lib/formato';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';
import type { ItemExistente } from '../../../lib/novoItem';
import { AjusteEstoque } from './AjusteEstoque';
import { NovoItem, type TipoNovo } from './NovoItem';

type Produto = {
  id: string;
  nome: string;
  preco: string;
  codigo_barras: string | null;
  controla_estoque: boolean;
  estoque_atual: string;
  estoque_minimo: string;
};

type Servico = { id: string; nome: string; preco: string; duracao_minutos: number | null };

type Cliente = { id: string; nome: string; telefone: string | null; documento: string | null };

const ABAS = ['produtos', 'servicos', 'clientes'] as const;
type Aba = (typeof ABAS)[number];

const TIPO_DA_ABA: Record<Aba, TipoNovo> = {
  produtos: 'produto',
  servicos: 'servico',
  clientes: 'cliente',
};

const ROTULO_NOVO: Record<Aba, string> = {
  produtos: 'Novo produto',
  servicos: 'Novo serviço',
  clientes: 'Novo cliente',
};

export default function Catalogo() {
  const { token } = useEmpresa();
  const [aba, setAba] = useState<Aba>('produtos');
  const [busca, setBusca] = useState('');
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [servicos, setServicos] = useState<Servico[]>([]);
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [abrindoNovo, setAbrindoNovo] = useState(false);
  const [editando, setEditando] = useState<ItemExistente | null>(null);
  const [ajustando, setAjustando] = useState<Produto | null>(null);

  const carregar = useCallback(async () => {
    if (!token) return;
    setCarregando(true);
    setErro(null);
    try {
      const [p, s, c] = await Promise.all([
        api<Produto[]>('/catalogo/produtos', { token, busca: { busca } }),
        api<Servico[]>('/catalogo/servicos', { token, busca: { busca } }),
        api<Cliente[]>('/catalogo/clientes', { token, busca: { busca } }),
      ]);
      setProdutos(p);
      setServicos(s);
      setClientes(c);
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.');
    } finally {
      setCarregando(false);
    }
  }, [token, busca]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  async function arquivar(caminho: string) {
    if (!confirm('Arquivar este item? Ele some das listas, mas o histórico continua de pé.')) {
      return;
    }
    try {
      await api(caminho, { metodo: 'DELETE', token });
      await carregar();
    } catch (f) {
      setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível arquivar.');
    }
  }

  const abaixoDoMinimo = (p: Produto) =>
    p.controla_estoque && Number(p.estoque_atual) <= Number(p.estoque_minimo);

  return (
    <>
      <TituloPagina
        titulo="Catálogo"
        acao={
          <div className="filtro-periodo">
            <input
              className="campo"
              placeholder="Buscar por nome"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
            <Botao onClick={() => setAbrindoNovo(true)}>{ROTULO_NOVO[aba]}</Botao>
          </div>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}

      <div className="abas">
        {ABAS.map((nome) => (
          <button
            key={nome}
            type="button"
            className={`chip ${aba === nome ? 'selecionado' : ''}`}
            onClick={() => setAba(nome)}
          >
            {nome === 'produtos'
              ? `Produtos (${produtos.length})`
              : nome === 'servicos'
                ? `Serviços (${servicos.length})`
                : `Clientes (${clientes.length})`}
          </button>
        ))}
      </div>

      <section className="card">
        {carregando ? (
          <div className="carregando">Carregando…</div>
        ) : aba === 'produtos' ? (
          produtos.length === 0 ? (
            <Vazio
              mensagem="Nenhum produto cadastrado."
              acao={
                <Botao variante="secundario" onClick={() => setAbrindoNovo(true)}>
                  Cadastrar o primeiro produto
                </Botao>
              }
            />
          ) : (
            <table className="tabela">
              <thead>
                <tr>
                  <th>Produto</th>
                  <th>Código de barras</th>
                  <th className="num">Estoque</th>
                  <th className="num">Preço</th>
                  <th className="acoes-col" />
                </tr>
              </thead>
              <tbody>
                {produtos.map((p) => (
                  <tr key={p.id}>
                    <td>
                      {p.nome}
                      {/* Cor sozinha não avisa ninguém: quem está com pressa no balcão
                          precisa de uma palavra. */}
                      {abaixoDoMinimo(p) ? <Badge estado="vencido">REPOR</Badge> : null}
                    </td>
                    <td className="caption mono">{p.codigo_barras ?? '—'}</td>
                    <td className={`num valor ${abaixoDoMinimo(p) ? 'saida' : ''}`}>
                      {p.controla_estoque ? quantidade(p.estoque_atual) : '—'}
                    </td>
                    <td className="num">
                      <Valor valor={p.preco} />
                    </td>
                    <td className="acoes-col">
                      {p.controla_estoque ? (
                        <button
                          type="button"
                          className="acao-linha"
                          onClick={() => setAjustando(p)}
                        >
                          Estoque
                        </button>
                      ) : null}
                      <button type="button" className="acao-linha" onClick={() => setEditando(p)}>
                        Editar
                      </button>
                      <button
                        type="button"
                        className="acao-linha perigo"
                        onClick={() => arquivar(`/catalogo/produtos/${p.id}`)}
                        aria-label={`Arquivar ${p.nome}`}
                      >
                        Arquivar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        ) : aba === 'servicos' ? (
          servicos.length === 0 ? (
            <Vazio
              mensagem="Nenhum serviço cadastrado."
              acao={
                <Botao variante="secundario" onClick={() => setAbrindoNovo(true)}>
                  Cadastrar o primeiro serviço
                </Botao>
              }
            />
          ) : (
            <table className="tabela">
              <thead>
                <tr>
                  <th>Serviço</th>
                  <th className="num">Duração</th>
                  <th className="num">Preço</th>
                  <th className="acoes-col" />
                </tr>
              </thead>
              <tbody>
                {servicos.map((s) => (
                  <tr key={s.id}>
                    <td>{s.nome}</td>
                    <td className="num caption">
                      {s.duracao_minutos ? `${s.duracao_minutos} min` : '—'}
                    </td>
                    <td className="num">
                      <Valor valor={s.preco} />
                    </td>
                    <td className="acoes-col">
                      <button type="button" className="acao-linha" onClick={() => setEditando(s)}>
                        Editar
                      </button>
                      <button
                        type="button"
                        className="acao-linha perigo"
                        onClick={() => arquivar(`/catalogo/servicos/${s.id}`)}
                        aria-label={`Arquivar ${s.nome}`}
                      >
                        Arquivar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        ) : clientes.length === 0 ? (
          <Vazio
            mensagem="Nenhum cliente cadastrado."
            acao={
              <Botao variante="secundario" onClick={() => setAbrindoNovo(true)}>
                Cadastrar o primeiro cliente
              </Botao>
            }
          />
        ) : (
          <table className="tabela">
            <thead>
              <tr>
                <th>Cliente</th>
                <th>Telefone</th>
                <th>Documento</th>
                <th className="acoes-col" />
              </tr>
            </thead>
            <tbody>
              {clientes.map((c) => (
                <tr key={c.id}>
                  <td>{c.nome}</td>
                  <td className="caption">{c.telefone ?? '—'}</td>
                  <td className="caption mono">{c.documento ?? '—'}</td>
                  <td className="acoes-col">
                    <button type="button" className="acao-linha" onClick={() => setEditando(c)}>
                      Editar
                    </button>
                    <button
                      type="button"
                      className="acao-linha perigo"
                      onClick={() => arquivar(`/catalogo/clientes/${c.id}`)}
                      aria-label={`Arquivar ${c.nome}`}
                    >
                      Arquivar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {abrindoNovo ? (
        <NovoItem
          tipo={TIPO_DA_ABA[aba]}
          aoFechar={() => setAbrindoNovo(false)}
          aoCriar={async () => {
            setAbrindoNovo(false);
            await carregar();
          }}
        />
      ) : null}

      {editando ? (
        <NovoItem
          tipo={TIPO_DA_ABA[aba]}
          item={editando}
          aoFechar={() => setEditando(null)}
          aoCriar={async () => {
            setEditando(null);
            await carregar();
          }}
        />
      ) : null}

      {ajustando ? (
        <AjusteEstoque
          produto={ajustando}
          aoFechar={() => setAjustando(null)}
          aoAjustar={async () => {
            setAjustando(null);
            await carregar();
          }}
        />
      ) : null}
    </>
  );
}
