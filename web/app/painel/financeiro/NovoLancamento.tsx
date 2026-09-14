'use client';

/**
 * Folha de lançamento manual: a despesa (ou receita) que não nasce de uma venda.
 *
 * Sem ela o módulo financeiro era um relatório de vendas com outro nome: só entrava o
 * que o PDV empurrava, e aluguel, energia, fornecedor e retirada do dono não tinham
 * onde ser registrados. A rota existia desde a Fase 3 — faltava tela.
 *
 * A criação de categoria mora aqui dentro, e não numa tela de cadastro à parte, porque
 * a hora em que a pessoa descobre que falta a categoria "Energia" é exatamente a hora
 * em que ela está lançando a conta de luz. Mandar sair da folha para cadastrar e voltar
 * custaria o lançamento.
 */
import { useEffect, useState } from 'react';
import { Aviso, Botao, Campo, Rotulo } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import {
  type CamposLancamento,
  FREQUENCIAS,
  type Frequencia,
  type TipoLancamento,
  camposVazios,
  montarPayloadLancamento,
  validarLancamento,
} from '../../../lib/lancamento';
import { formatarMoedaAoSair } from '../../../lib/numero';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

export type Categoria = { id: string; nome: string; tipo: TipoLancamento; cor: string };

/** Cor neutra do design system — o backend usa a mesma como padrão de categoria. */
const COR_PADRAO = '#767d8c';

export function NovoLancamento({
  hoje,
  aoCriar,
  aoFechar,
}: {
  hoje: string;
  aoCriar: () => void;
  aoFechar: () => void;
}) {
  const { token } = useEmpresa();
  const [campos, setCampos] = useState<CamposLancamento>(() => camposVazios(hoje));
  const [categorias, setCategorias] = useState<Categoria[]>([]);
  const [novaCategoria, setNovaCategoria] = useState('');
  const [criandoCategoria, setCriandoCategoria] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const definir = <K extends keyof CamposLancamento>(campo: K, valor: CamposLancamento[K]) =>
    setCampos((c) => ({ ...c, [campo]: valor }));

  useEffect(() => {
    if (!token) return;
    api<Categoria[]>('/financeiro/categorias', { token })
      .then(setCategorias)
      .catch(() => setCategorias([]));
  }, [token]);

  // Categoria de despesa não serve para receita: trocar o tipo limpa a escolha em vez
  // de mandar para o backend um vínculo que não faz sentido.
  const doTipo = categorias.filter((c) => c.tipo === campos.tipo);
  useEffect(() => {
    if (campos.categoriaId && !doTipo.some((c) => c.id === campos.categoriaId)) {
      definir('categoriaId', '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [campos.tipo, categorias]);

  async function criarCategoria() {
    const nome = novaCategoria.trim();
    if (!nome) return;
    setErro(null);
    try {
      const criada = await api<Categoria>('/financeiro/categorias', {
        metodo: 'POST',
        token,
        corpo: { nome, tipo: campos.tipo, cor: COR_PADRAO },
      });
      setCategorias((atual) => [...atual, criada]);
      definir('categoriaId', criada.id);
      setNovaCategoria('');
      setCriandoCategoria(false);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível criar a categoria.');
    }
  }

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    const problemas = validarLancamento(campos);
    if (problemas.length > 0) {
      setErro(problemas[0].mensagem);
      return;
    }

    setEnviando(true);
    try {
      await api('/financeiro/lancamentos', {
        metodo: 'POST',
        token,
        corpo: montarPayloadLancamento(campos),
      });
      aoCriar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível salvar.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="overlay" role="dialog" aria-label="Novo lançamento">
      <form className="sheet" onSubmit={submeter}>
        <div className="alca" />
        <div className="sheet-topo">
          <h2 className="subtitulo">Novo lançamento</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        {/* Despesa primeiro: receita quase sempre entra sozinha pela venda. */}
        <div className="alternador" role="radiogroup" aria-label="Tipo do lançamento">
          {(['DESPESA', 'RECEITA'] as TipoLancamento[]).map((t) => (
            <button
              key={t}
              type="button"
              role="radio"
              aria-checked={campos.tipo === t}
              className={`alternador-opcao ${campos.tipo === t ? `ativo ${t.toLowerCase()}` : ''}`}
              onClick={() => definir('tipo', t)}
            >
              {t === 'DESPESA' ? 'Saída' : 'Entrada'}
            </button>
          ))}
        </div>

        <Campo
          rotulo="Descrição"
          placeholder="ex.: Aluguel de setembro"
          valor={campos.descricao}
          aoMudar={(v) => definir('descricao', v)}
          obrigatorio
        />

        <div className="grade-cores">
          <Campo
            rotulo="Valor"
            placeholder="0,00"
            inputMode="decimal"
            valor={campos.valor}
            aoMudar={(v) => definir('valor', v)}
            aoSair={(v) => definir('valor', formatarMoedaAoSair(v))}
            obrigatorio
          />
          <Campo
            rotulo="Data"
            tipo="date"
            valor={campos.data}
            aoMudar={(v) => definir('data', v)}
            obrigatorio
          />
        </div>

        <label className="campo-bloco">
          <span className="rotulo">Categoria</span>
          <select
            className="campo"
            value={campos.categoriaId}
            onChange={(e) => definir('categoriaId', e.target.value)}
          >
            <option value="">Sem categoria</option>
            {doTipo.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome}
              </option>
            ))}
          </select>
        </label>

        {criandoCategoria ? (
          <div className="linha-inline">
            <input
              className="campo"
              value={novaCategoria}
              placeholder="Nome da categoria"
              aria-label="Nome da nova categoria"
              onChange={(e) => setNovaCategoria(e.target.value)}
              // Enter aqui salvaria o lançamento inteiro pela metade.
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  void criarCategoria();
                }
              }}
            />
            <Botao variante="secundario" onClick={() => void criarCategoria()}>
              Criar
            </Botao>
          </div>
        ) : (
          <button type="button" className="link-acao" onClick={() => setCriandoCategoria(true)}>
            + Nova categoria
          </button>
        )}

        <label
          className="campo-bloco"
          style={{ flexDirection: 'row', alignItems: 'center', gap: 'var(--space-3)' }}
        >
          <button
            type="button"
            role="switch"
            aria-checked={campos.pago}
            aria-label="Já foi pago"
            className={`interruptor ${campos.pago ? 'ligado' : ''}`}
            onClick={() => definir('pago', !campos.pago)}
          >
            <span className="pino" />
          </button>
          <span className="rotulo" style={{ margin: 0 }}>
            {campos.pago
              ? campos.tipo === 'DESPESA'
                ? 'Já paguei'
                : 'Já recebi'
              : campos.tipo === 'DESPESA'
                ? 'Ainda vou pagar'
                : 'Ainda vou receber'}
          </span>
        </label>

        <Rotulo>Repetição</Rotulo>
        <label className="campo-bloco">
          <span className="rotulo">Com que frequência</span>
          <select
            className="campo"
            value={campos.frequencia}
            onChange={(e) => definir('frequencia', e.target.value as Frequencia | '')}
          >
            <option value="">Não repete</option>
            {FREQUENCIAS.map((f) => (
              <option key={f.valor} value={f.valor}>
                {f.rotulo}
              </option>
            ))}
          </select>
        </label>

        {campos.frequencia ? (
          <Campo
            rotulo="Repetir até (opcional)"
            tipo="date"
            valor={campos.recorrenciaAte}
            aoMudar={(v) => definir('recorrenciaAte', v)}
          />
        ) : null}

        {erro ? <Aviso>{erro}</Aviso> : null}

        <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
          {enviando ? 'Salvando…' : 'Salvar lançamento'}
        </Botao>
      </form>
    </div>
  );
}
