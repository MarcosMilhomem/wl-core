'use client';

/**
 * Início: o dia de hoje primeiro, o mês depois, e o que precisa de atenção.
 *
 * A ordem não é decorativa. Quem abre este painel de manhã quer saber duas coisas —
 * quanto entrou hoje e o que fazer agora — e nenhuma delas é o fechamento do mês. A
 * versão anterior abria com totais mensais e não tinha, em nenhum canto, um caminho
 * para registrar uma venda: a tela mais vista do sistema não levava à tela que dá
 * dinheiro.
 */
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { GraficoCategorias, type LinhaCategoria } from '../../components/GraficoCategorias';
import { GraficoLinha } from '../../components/GraficoLinha';
import { Aviso, Indicador, TituloPagina, Vazio } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import { brl, hojeIso, mesAtual, quantidade } from '../../lib/formato';
import { type LancamentoParaSerie, type PontoSerie, calcularSerie } from '../../lib/serieFinanceira';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

type Resumo = {
  receitas: string;
  despesas: string;
  saldo: string;
  a_receber: string;
  a_pagar: string;
  por_categoria: LinhaCategoria[];
};

type Produto = { id: string; nome: string; estoque_atual: string; estoque_minimo: string };

export default function Inicio() {
  const { token, modulosAtivos, marca } = useEmpresa();
  const [resumo, setResumo] = useState<Resumo | null>(null);
  const [hoje, setHoje] = useState<Resumo | null>(null);
  const [serie, setSerie] = useState<PontoSerie[]>([]);
  const [baixos, setBaixos] = useState<Produto[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const temFinanceiro = modulosAtivos.has('financeiro');
  const temCatalogo = modulosAtivos.has('catalogo');

  useEffect(() => {
    if (!token) return;
    const { inicio, fim } = mesAtual();
    const dia = hojeIso();

    // Cada bloco depende do seu módulo: sem financeiro, nem pedimos o resumo.
    Promise.all([
      temFinanceiro
        ? api<Resumo>('/financeiro/resumo', { token, busca: { inicio, fim } })
        : Promise.resolve(null),
      // O mesmo endpoint com a janela de um dia: "quanto entrou hoje" é a primeira
      // pergunta de quem abre o painel, e não dá para derivá-la do total do mês.
      temFinanceiro
        ? api<Resumo>('/financeiro/resumo', { token, busca: { inicio: dia, fim: dia } })
        : Promise.resolve(null),
      temCatalogo
        ? api<Produto[]>('/catalogo/produtos/abaixo-do-minimo', { token })
        : Promise.resolve([]),
      // Lançamentos crus do mês, para a linha do tempo — o resumo só dá o total do
      // período, não a evolução dia a dia.
      temFinanceiro
        ? api<LancamentoParaSerie[]>('/financeiro/lancamentos', { token, busca: { inicio, fim } })
        : Promise.resolve([]),
    ])
      .then(([r, h, p, lancamentos]) => {
        setResumo(r);
        setHoje(h);
        setBaixos(p ?? []);
        setSerie(calcularSerie(lancamentos ?? [], inicio, fim));
      })
      .catch((falha) =>
        setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível carregar.'),
      )
      .finally(() => setCarregando(false));
  }, [token, temFinanceiro, temCatalogo]);

  if (carregando) return <div className="carregando">Carregando…</div>;

  return (
    <>
      <TituloPagina
        titulo={marca?.nomeExibicao ?? 'Início'}
        acao={
          modulosAtivos.has('vendas') ? (
            <Link className="botao primario" href="/venda">
              Nova venda
            </Link>
          ) : null
        }
      />
      {erro ? <Aviso>{erro}</Aviso> : null}

      {hoje ? (
        <section className="faixa-hoje">
          <div>
            <span className="rotulo">Entrou hoje</span>
            <div className="display">{brl(hoje.receitas)}</div>
          </div>
          <div className="hoje-detalhes">
            <div>
              <span className="rotulo">Saiu hoje</span>
              <div className="valor saida">{brl(hoje.despesas)}</div>
            </div>
            <div>
              <span className="rotulo">Fiado em aberto</span>
              <div className="valor">{brl(resumo?.a_receber ?? 0)}</div>
            </div>
          </div>
        </section>
      ) : null}

      {resumo ? (
        <section className="grade-indicadores">
          <Indicador rotulo="Receitas do mês" valor={brl(resumo.receitas)} tom="positivo" />
          <Indicador rotulo="Despesas do mês" valor={brl(resumo.despesas)} tom="negativo" />
          <Indicador
            rotulo="Saldo"
            valor={brl(resumo.saldo)}
            tom={Number(resumo.saldo) >= 0 ? 'positivo' : 'negativo'}
          />
          <Indicador
            rotulo="A receber"
            valor={brl(resumo.a_receber)}
            detalhe={`A pagar: ${brl(resumo.a_pagar)} · ver quem deve →`}
            href="/painel/financeiro/devedores"
          />
        </section>
      ) : null}

      {temFinanceiro ? (
        <GraficoLinha pontos={serie} titulo="Tendência — mês atual" />
      ) : null}

      <div className="grade-dupla">
        {resumo ? (
          <GraficoCategorias linhas={resumo.por_categoria} titulo="Por categoria — mês atual" />
        ) : null}

        {temCatalogo ? (
          <section className="card">
            <div className="rotulo">Estoque baixo</div>
            {baixos.length === 0 ? (
              <Vazio mensagem="Nenhum produto abaixo do mínimo." />
            ) : (
              <table className="tabela">
                <thead>
                  <tr>
                    <th>Produto</th>
                    <th className="num">Atual</th>
                    <th className="num">Mínimo</th>
                  </tr>
                </thead>
                <tbody>
                  {baixos.map((p) => (
                    <tr key={p.id}>
                      <td>{p.nome}</td>
                      <td className="num valor saida">{quantidade(p.estoque_atual)}</td>
                      <td className="num valor">{quantidade(p.estoque_minimo)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {/* Ver o alerta sem poder agir nele é meio caminho: daqui se dá entrada. */}
            {baixos.length > 0 ? (
              <Link className="link-acao" href="/painel/catalogo">
                Repor no catálogo →
              </Link>
            ) : null}
          </section>
        ) : null}
      </div>
    </>
  );
}
