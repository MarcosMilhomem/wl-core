'use client';

/**
 * Venda rápida — a tela do balcão.
 *
 * Critério de pronto da Fase 1: fechar uma venda completa pela interface e ver o
 * estoque baixar e o lançamento aparecer no financeiro, sem passo manual. A parte
 * "sem passo manual" é do backend, numa transação (ADR 0006); aqui é a parte "pela
 * interface", que faltava.
 */
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Scanner } from '../../components/Scanner';
import { Aviso, Botao, Vazio } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import {
  type ItemCarrinho,
  type ItemCatalogo,
  type Pagamento,
  adicionar,
  alterarQuantidade,
  deCentavos,
  falta,
  montarPayload,
  remover,
  semEstoque,
  subtotalCentavos,
  totalCentavos,
  validar,
} from '../../lib/carrinho';
import { brl } from '../../lib/formato';
import { criarEscutaDeLeitorUsb } from '../../lib/scanner';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';
import { Pagamentos } from './Pagamentos';

type ProdutoApi = {
  id: string;
  nome: string;
  preco: string;
  codigo_barras: string | null;
  controla_estoque: boolean;
  estoque_atual: string;
};

type ServicoApi = { id: string; nome: string; preco: string };

export default function Venda() {
  const { token, marca } = useEmpresa();

  const [busca, setBusca] = useState('');
  const [produtos, setProdutos] = useState<ProdutoApi[]>([]);
  const [servicos, setServicos] = useState<ServicoApi[]>([]);
  const [carrinho, setCarrinho] = useState<ItemCarrinho[]>([]);
  const [scannerAberto, setScannerAberto] = useState(false);
  const [pagando, setPagando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const buscaRef = useRef<HTMLInputElement>(null);

  // ---------------------------------------------------------------- catálogo --
  useEffect(() => {
    if (!token) return;
    const t = setTimeout(() => {
      Promise.all([
        api<ProdutoApi[]>('/catalogo/produtos', { token, busca: { busca } }),
        api<ServicoApi[]>('/catalogo/servicos', { token, busca: { busca } }),
      ])
        .then(([p, s]) => {
          setProdutos(p);
          setServicos(s);
        })
        .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Falha ao buscar.'));
    }, 200); // respiro entre teclas, para não disparar uma busca por letra
    return () => clearTimeout(t);
  }, [token, busca]);

  const adicionarItem = useCallback((item: ItemCatalogo, quantidade = 1) => {
    setCarrinho((atual) => adicionar(atual, item, quantidade));
    setSucesso(null);
  }, []);

  // ------------------------------------------------------------- leitura ------
  const buscarPorCodigo = useCallback(
    async (codigo: string) => {
      if (!token) return;
      setErro(null);
      try {
        const achados = await api<ProdutoApi[]>('/catalogo/produtos', {
          token,
          busca: { codigo_barras: codigo },
        });
        if (achados.length === 0) {
          setErro(`Nenhum produto com o código ${codigo}.`);
          return;
        }
        adicionarItem({ ...achados[0], tipo: 'produto' });
        setScannerAberto(false);
      } catch (f) {
        setErro(f instanceof ErroApi ? f.detalhe : 'Falha ao buscar o código.');
      }
    },
    [token, adicionarItem],
  );

  // Leitor USB de balcão se comporta como teclado: escuta global, sem campo focado.
  useEffect(() => {
    if (scannerAberto || pagando) return;
    const escuta = criarEscutaDeLeitorUsb((codigo) => void buscarPorCodigo(codigo));
    window.addEventListener('keydown', escuta);
    return () => window.removeEventListener('keydown', escuta);
  }, [scannerAberto, pagando, buscarPorCodigo]);

  // ------------------------------------------------------------------ venda ---
  const subtotal = subtotalCentavos(carrinho);
  const total = totalCentavos(carrinho);
  const alertaEstoque = useMemo(() => semEstoque(carrinho), [carrinho]);

  async function fecharVenda(pagamentos: Pagamento[], clienteId: string | null) {
    const problemas = validar(carrinho, pagamentos, clienteId);
    if (problemas.length > 0) throw new Error(problemas[0].mensagem);

    const pedido = await api<{ numero: number }>('/vendas/', {
      metodo: 'POST',
      token,
      corpo: montarPayload(carrinho, pagamentos, clienteId),
    });

    setCarrinho([]);
    setPagando(false);
    setBusca('');
    setSucesso(`Venda nº ${pedido.numero} fechada. Estoque e financeiro já atualizados.`);
    buscaRef.current?.focus();
  }

  const resultados: (ItemCatalogo & { detalhe: string })[] = [
    ...produtos.map((p) => ({
      id: p.id,
      nome: p.nome,
      preco: p.preco,
      tipo: 'produto' as const,
      controla_estoque: p.controla_estoque,
      estoque_atual: p.estoque_atual,
      detalhe: p.controla_estoque ? `${Number(p.estoque_atual)} em estoque` : 'sem controle',
    })),
    ...servicos.map((s) => ({
      id: s.id,
      nome: s.nome,
      preco: s.preco,
      tipo: 'servico' as const,
      detalhe: 'serviço',
    })),
  ];

  return (
    <>
      {/* 1 — header da empresa */}
      <header className="mob-header">
        <div className="mob-header-topo">
          <Link href="/painel" className="voltar" aria-label="Voltar ao painel">
            ←
          </Link>
          <span className="mob-titulo">{marca?.nomeExibicao ?? 'Venda'}</span>
        </div>
        <div className="campo-header">
          <input
            ref={buscaRef}
            className="campo-invertido"
            placeholder="Buscar produto ou serviço"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
          <button
            type="button"
            className="botao-scanner"
            onClick={() => setScannerAberto(true)}
            aria-label="Ler código de barras"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 strokeWidth="2.2" strokeLinecap="round">
              <path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2M7 8v8M11 8v8M15 8v8" />
            </svg>
          </button>
        </div>
      </header>

      {/* 2 — área rolável */}
      <div className="mob-rolavel">
        {erro ? <Aviso>{erro}</Aviso> : null}
        {sucesso ? <Aviso tom="info">{sucesso}</Aviso> : null}

        {alertaEstoque.length > 0 ? (
          <Aviso>
            Estoque insuficiente: {alertaEstoque.map((i) => i.nome).join(', ')}. A venda será
            recusada.
          </Aviso>
        ) : null}

        <div className="venda-colunas">
        <section
          className={`card venda-carrinho${carrinho.length === 0 ? ' venda-carrinho-vazio' : ''}`}
        >
            <div className="rotulo">Itens da venda</div>
            {carrinho.length === 0 ? (
              /* Some da tela no mobile (a moldura de celular não tem espaço de sobra
                 pra um painel vazio); no desktop fica sempre visível — a coluna do
                 carrinho é fixa ali, e some/aparecer conforme o primeiro item entra
                 empurraria o catálogo de lugar a cada venda. */
              <Vazio mensagem="Nenhum item ainda. Toque num produto ao lado para começar." />
            ) : (
            carrinho.map((item) => (
              <div key={item.chave} className="linha-item">
                {/* Nome na própria linha: com estepper + total na mesma linha o nome
                    sobrava menos de 50px em 375px de tela e virava "Espet…". */}
                <div className="linha-item-topo">
                  <strong className="linha-item-nome">{item.nome}</strong>
                  <button
                    type="button"
                    className="remover"
                    onClick={() => setCarrinho((c) => remover(c, item.chave))}
                    aria-label={`Remover ${item.nome}`}
                  >
                    ✕
                  </button>
                </div>
                <div className="linha-item-baixo">
                  <span className="caption">{brl(deCentavos(item.precoCentavos))} cada</span>
                  <div className="contador">
                    <button
                      type="button"
                      onClick={() =>
                        setCarrinho((c) => alterarQuantidade(c, item.chave, item.quantidade - 1))
                      }
                      aria-label={`Menos um ${item.nome}`}
                    >
                      −
                    </button>
                    <span className="valor">{item.quantidade}</span>
                    <button
                      type="button"
                      onClick={() =>
                        setCarrinho((c) => alterarQuantidade(c, item.chave, item.quantidade + 1))
                      }
                      aria-label={`Mais um ${item.nome}`}
                    >
                      +
                    </button>
                  </div>
                  <span className="valor linha-total">
                    {brl(deCentavos(item.precoCentavos * item.quantidade))}
                  </span>
                </div>
              </div>
            )))}
          </section>

        <section className="card venda-catalogo">
          <div className="rotulo">{busca ? 'Resultados' : 'Catálogo'}</div>
          {resultados.length === 0 ? (
            <div className="vazio">
              <p>{busca ? 'Nada encontrado.' : 'Nenhum item cadastrado ainda.'}</p>
            </div>
          ) : (
            resultados.map((item) => (
              <button
                key={`${item.tipo}:${item.id}`}
                type="button"
                className="linha-catalogo"
                onClick={() => adicionarItem(item)}
              >
                <div className="linha-nome">
                  <strong>{item.nome}</strong>
                  <span className="caption">{item.detalhe}</span>
                </div>
                <span className="valor">{brl(item.preco)}</span>
              </button>
            ))
          )}
        </section>
        </div>
      </div>

      {/* 3 — rodapé de ação */}
      <footer className="mob-rodape">
        <div className="mob-total">
          <span className="rotulo">Total</span>
          <span className="display">{brl(deCentavos(total))}</span>
        </div>
        <Botao onClick={() => setPagando(true)} desabilitado={carrinho.length === 0}>
          {carrinho.length === 0
            ? 'Adicione um item'
            : `Cobrar ${brl(deCentavos(total))}`}
        </Botao>
      </footer>

      {scannerAberto ? (
        <Scanner aoLer={(codigo) => void buscarPorCodigo(codigo)} aoFechar={() => setScannerAberto(false)} />
      ) : null}

      {pagando ? (
        <Pagamentos
          totalCentavos={total}
          subtotalCentavos={subtotal}
          carrinho={carrinho}
          aoConfirmar={fecharVenda}
          aoFechar={() => setPagando(false)}
        />
      ) : null}
    </>
  );
}
