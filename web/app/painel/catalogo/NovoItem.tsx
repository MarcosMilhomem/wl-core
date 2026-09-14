'use client';

/**
 * Folha de cadastro: produto, serviço ou cliente.
 *
 * É o formulário que faltava desde a Fase 4 — a tela de catálogo só listava. Sem ele,
 * não existe caminho pela interface para colocar um produto no catálogo, e sem produto
 * não há o que vender: o fluxo inteiro (catálogo → PDV → financeiro) travava aqui.
 *
 * Reaproveita as classes `.overlay`/`.sheet` já usadas pelo leitor de código de barras e
 * pela folha de pagamento da venda (`components/Scanner.tsx`, `app/venda/Pagamentos.tsx`).
 * A montagem do payload vive em `lib/novoItem.ts`, testável sem esta tela.
 */
import { useState } from 'react';
import { Aviso, Botao, Campo } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import {
  CAMPOS_VAZIOS,
  type CamposNovoItem,
  type ItemExistente,
  type TipoNovoItem,
  camposDoItem,
  montarPayloadNovoItem,
  validarNovoItem,
} from '../../../lib/novoItem';
import { filtrarInteiro, formatarMoedaAoSair, formatarQuantidadeAoSair } from '../../../lib/numero';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

export type TipoNovo = TipoNovoItem;

const TITULOS: Record<TipoNovoItem, string> = {
  produto: 'Novo produto',
  servico: 'Novo serviço',
  cliente: 'Novo cliente',
};

const TITULOS_EDICAO: Record<TipoNovoItem, string> = {
  produto: 'Editar produto',
  servico: 'Editar serviço',
  cliente: 'Editar cliente',
};

const ROTAS: Record<TipoNovoItem, string> = {
  produto: '/catalogo/produtos',
  servico: '/catalogo/servicos',
  cliente: '/catalogo/clientes',
};

export function NovoItem({
  tipo,
  item,
  aoCriar,
  aoFechar,
}: {
  tipo: TipoNovoItem;
  /** Presente = edição; ausente = cadastro. */
  item?: ItemExistente;
  aoCriar: () => void;
  aoFechar: () => void;
}) {
  const { token } = useEmpresa();
  const editando = item != null;
  const [campos, setCampos] = useState<CamposNovoItem>(() =>
    item ? camposDoItem(item) : CAMPOS_VAZIOS,
  );
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const definir = <K extends keyof CamposNovoItem>(campo: K, valor: CamposNovoItem[K]) =>
    setCampos((c) => ({ ...c, [campo]: valor }));

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    const problemas = validarNovoItem(tipo, campos);
    if (problemas.length > 0) {
      setErro(problemas[0].mensagem);
      return;
    }

    setEnviando(true);
    try {
      await api(editando ? `${ROTAS[tipo]}/${item.id}` : ROTAS[tipo], {
        metodo: editando ? 'PUT' : 'POST',
        token,
        corpo: montarPayloadNovoItem(tipo, campos),
      });
      aoCriar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível salvar.');
    } finally {
      setEnviando(false);
    }
  }

  const titulo = editando ? TITULOS_EDICAO[tipo] : TITULOS[tipo];

  return (
    <div className="overlay" role="dialog" aria-label={titulo}>
      <form className="sheet" onSubmit={submeter}>
        <div className="alca" />
        <div className="sheet-topo">
          <h2 className="subtitulo">{titulo}</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        <Campo
          rotulo={tipo === 'cliente' ? 'Nome' : 'Nome do item'}
          valor={campos.nome}
          aoMudar={(v) => definir('nome', v)}
          obrigatorio
        />

        {tipo !== 'cliente' ? (
          <Campo
            rotulo="Preço"
            placeholder="0,00"
            inputMode="decimal"
            valor={campos.preco}
            aoMudar={(v) => definir('preco', v)}
            aoSair={(v) => definir('preco', formatarMoedaAoSair(v))}
            obrigatorio
          />
        ) : null}

        {tipo === 'produto' ? (
          <>
            <Campo
              rotulo="Código de barras (opcional)"
              valor={campos.codigoBarras}
              aoMudar={(v) => definir('codigoBarras', v)}
              placeholder="Bipe ou digite"
            />
            <label
              className="campo-bloco"
              style={{ flexDirection: 'row', alignItems: 'center', gap: 'var(--space-3)' }}
            >
              <button
                type="button"
                role="switch"
                aria-checked={campos.controlaEstoque}
                className={`interruptor ${campos.controlaEstoque ? 'ligado' : ''}`}
                onClick={() => definir('controlaEstoque', !campos.controlaEstoque)}
              >
                <span className="pino" />
              </button>
              <span className="rotulo" style={{ margin: 0 }}>
                Controla estoque
              </span>
            </label>
            {campos.controlaEstoque ? (
              <div className="grade-cores">
                {/* Na edição o saldo não é campo: mexer nele por aqui apagaria o
                    histórico. Quem muda saldo é o ajuste, que grava movimento. */}
                {editando ? (
                  <div className="campo-bloco">
                    <span className="rotulo">Estoque atual</span>
                    <p className="caption" style={{ margin: 0 }}>
                      {campos.estoqueInicial} — use “Estoque” na lista para dar entrada
                      ou baixa.
                    </p>
                  </div>
                ) : (
                  <Campo
                    rotulo="Estoque inicial"
                    placeholder="0"
                    inputMode="decimal"
                    valor={campos.estoqueInicial}
                    aoMudar={(v) => definir('estoqueInicial', v)}
                    aoSair={(v) => definir('estoqueInicial', formatarQuantidadeAoSair(v))}
                  />
                )}
                <Campo
                  rotulo="Estoque mínimo"
                  placeholder="0"
                  inputMode="decimal"
                  valor={campos.estoqueMinimo}
                  aoMudar={(v) => definir('estoqueMinimo', v)}
                  aoSair={(v) => definir('estoqueMinimo', formatarQuantidadeAoSair(v))}
                />
              </div>
            ) : null}
          </>
        ) : null}

        {tipo === 'servico' ? (
          <Campo
            rotulo="Duração em minutos (opcional)"
            placeholder="ex.: 30"
            inputMode="numeric"
            valor={campos.duracao}
            aoMudar={(v) => definir('duracao', filtrarInteiro(v))}
          />
        ) : null}

        {tipo === 'cliente' ? (
          <>
            <Campo
              rotulo="Telefone (opcional)"
              valor={campos.telefone}
              aoMudar={(v) => definir('telefone', v)}
            />
            <Campo
              rotulo="CPF ou CNPJ (opcional)"
              valor={campos.documento}
              aoMudar={(v) => definir('documento', v)}
            />
          </>
        ) : null}

        {erro ? <Aviso>{erro}</Aviso> : null}

        <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
          {enviando ? 'Salvando…' : editando ? 'Salvar alterações' : 'Salvar'}
        </Botao>
      </form>
    </div>
  );
}
