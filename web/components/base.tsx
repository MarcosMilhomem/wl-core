'use client';

/**
 * Componentes base do painel. Todos leem token — nenhum escreve hex.
 * A anatomia e a densidade seguem docs/design-system.md, seção "Painel web".
 */
import Link from 'next/link';
import { useState } from 'react';
import type { CSSProperties, InputHTMLAttributes, ReactNode } from 'react';
import { brl } from '../lib/formato';
import { Icone } from './Icone';

export function Card({
  children,
  style,
  onClick,
}: {
  children: ReactNode;
  style?: CSSProperties;
  onClick?: () => void;
}) {
  return (
    <div className="card" style={style} onClick={onClick} role={onClick ? 'button' : undefined}>
      {children}
    </div>
  );
}

export function Rotulo({ children }: { children: ReactNode }) {
  return <div className="rotulo">{children}</div>;
}

/** Cartão de indicador: rótulo, número grande em mono, variação opcional. */
export function Indicador({
  rotulo,
  valor,
  detalhe,
  tom = 'neutro',
  href,
}: {
  rotulo: string;
  valor: string;
  detalhe?: string;
  tom?: 'neutro' | 'positivo' | 'negativo';
  /** Presente = o cartão inteiro vira link (ex.: "A receber" → painel de devedores). */
  href?: string;
}) {
  const conteudo = (
    <>
      <Rotulo>{rotulo}</Rotulo>
      {/* Variação usa cor semântica, nunca a da marca. */}
      <div className={`metric tom-${tom}`}>{valor}</div>
      {detalhe ? <div className="caption">{detalhe}</div> : null}
    </>
  );
  if (href) {
    return (
      <Link href={href} className="card card-link">
        {conteudo}
      </Link>
    );
  }
  return <Card>{conteudo}</Card>;
}

export function Botao({
  children,
  onClick,
  variante = 'primario',
  type = 'button',
  desabilitado,
  style,
}: {
  children: ReactNode;
  onClick?: () => void;
  variante?: 'primario' | 'secundario' | 'confirmar';
  type?: 'button' | 'submit';
  desabilitado?: boolean;
  style?: CSSProperties;
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={desabilitado}
      className={`botao ${desabilitado ? 'desabilitado' : variante}`}
      style={style}
    >
      {children}
    </button>
  );
}

export function Campo({
  rotulo,
  valor,
  aoMudar,
  aoSair,
  tipo = 'text',
  placeholder,
  obrigatorio,
  inputMode,
}: {
  rotulo: string;
  valor: string;
  aoMudar: (v: string) => void;
  /** Reformata ao perder o foco — usado pelos campos de dinheiro e quantidade
   * (`lib/numero.ts`): mexer no texto a cada tecla empurraria o cursor. */
  aoSair?: (v: string) => void;
  tipo?: string;
  placeholder?: string;
  obrigatorio?: boolean;
  inputMode?: InputHTMLAttributes<HTMLInputElement>['inputMode'];
}) {
  // Senha nasce oculta; o olho é só o operador escolhendo revelar por um instante
  // pra conferir o que digitou — não muda o que é enviado.
  const [visivel, setVisivel] = useState(false);
  const ehSenha = tipo === 'password';

  return (
    <label className="campo-bloco">
      <span className="rotulo">{rotulo}</span>
      <div className={ehSenha ? 'campo-com-acao' : undefined}>
        <input
          className="campo"
          type={ehSenha && visivel ? 'text' : tipo}
          inputMode={inputMode}
          value={valor}
          placeholder={placeholder}
          required={obrigatorio}
          onChange={(e) => aoMudar(e.target.value)}
          onBlur={aoSair ? (e) => aoSair(e.target.value) : undefined}
        />
        {ehSenha ? (
          <button
            type="button"
            className="campo-acao"
            onClick={() => setVisivel((v) => !v)}
            aria-label={visivel ? 'Ocultar senha' : 'Mostrar senha'}
            // Não rouba o foco do campo ao clicar — senão o cursor pula fora
            // no meio da digitação.
            tabIndex={-1}
          >
            <Icone nome={visivel ? 'olho-fechado' : 'olho'} tamanho={17} />
          </button>
        ) : null}
      </div>
    </label>
  );
}

export function Badge({
  children,
  estado = 'recorrente',
  codigo,
}: {
  children: ReactNode;
  estado?: 'recorrente' | 'pago' | 'vencido';
  /** O conteúdo é um código (chave de assinatura), não uma palavra — aí sim mono,
   * pela regra de tipografia do design system. */
  codigo?: boolean;
}) {
  return <span className={`badge ${estado} ${codigo ? 'mono' : ''}`}>{children}</span>;
}

export function Valor({ valor, tom }: { valor: number | string; tom?: 'entrada' | 'saida' }) {
  return <span className={`valor ${tom ?? ''}`}>{brl(valor)}</span>;
}

/** Estado vazio: uma frase e, quando houver, a ação óbvia. Nunca só o cabeçalho. */
export function Vazio({ mensagem, acao }: { mensagem: string; acao?: ReactNode }) {
  return (
    <div className="vazio">
      <p>{mensagem}</p>
      {acao}
    </div>
  );
}

export function Aviso({ children, tom = 'erro' }: { children: ReactNode; tom?: 'erro' | 'info' }) {
  return <div className={`aviso ${tom}`}>{children}</div>;
}

export function TituloPagina({ titulo, acao }: { titulo: string; acao?: ReactNode }) {
  return (
    <header className="titulo-pagina">
      <h1>{titulo}</h1>
      {acao}
    </header>
  );
}
