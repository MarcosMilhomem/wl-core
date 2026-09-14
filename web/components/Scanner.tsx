'use client';

/**
 * Folha do leitor de código de barras.
 *
 * Some assim que lê: no balcão, o operador aponta, ouve o bipe e volta para a lista.
 * Um código repetido em sequência é ignorado por um instante — a câmera lê o mesmo
 * quadro várias vezes por segundo e somaria cinco unidades num aponte só.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  type PararLeitura,
  iniciarLeitura,
  porqueIndisponivel,
  temSuporteNativo,
} from '../lib/scanner';
import { Botao } from './base';

const MS_ENTRE_LEITURAS_IGUAIS = 1500;

export function Scanner({
  aoLer,
  aoFechar,
}: {
  aoLer: (codigo: string) => void;
  aoFechar: () => void;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const pararRef = useRef<PararLeitura | null>(null);
  const ultimaLeitura = useRef<{ codigo: string; em: number }>({ codigo: '', em: 0 });

  const [erro, setErro] = useState<string | null>(null);
  const [manual, setManual] = useState('');
  const indisponivel = porqueIndisponivel();

  const tratarLeitura = useCallback(
    (codigo: string) => {
      const agora = Date.now();
      const anterior = ultimaLeitura.current;
      if (anterior.codigo === codigo && agora - anterior.em < MS_ENTRE_LEITURAS_IGUAIS) return;
      ultimaLeitura.current = { codigo, em: agora };

      // Feedback tátil: no balcão, olhar para a tela custa tempo.
      navigator.vibrate?.(60);
      aoLer(codigo);
    },
    [aoLer],
  );

  useEffect(() => {
    if (indisponivel) return;
    let cancelado = false;

    (async () => {
      const video = videoRef.current;
      if (!video) return;
      const parar = await iniciarLeitura(
        video,
        (r) => tratarLeitura(r.codigo),
        (falha) => {
          const nome = (falha as { name?: string })?.name;
          setErro(
            nome === 'NotAllowedError'
              ? 'Permissão de câmera negada. Libere nas configurações do navegador ou digite o código.'
              : 'Não foi possível abrir a câmera. Digite o código abaixo.',
          );
        },
      );
      if (cancelado) parar();
      else pararRef.current = parar;
    })();

    return () => {
      cancelado = true;
      // Sem isto a luz da câmera fica acesa depois que a folha fecha.
      pararRef.current?.();
      pararRef.current = null;
    };
  }, [indisponivel, tratarLeitura]);

  const mensagemIndisponivel =
    indisponivel === 'inseguro'
      ? 'A câmera só funciona em HTTPS ou em localhost. No celular, use a digitação abaixo.'
      : indisponivel === 'sem-api'
        ? 'Este navegador não dá acesso à câmera. Digite o código abaixo.'
        : null;

  return (
    <div className="overlay" role="dialog" aria-label="Ler código de barras">
      <div className="sheet">
        <div className="alca" />

        <div className="sheet-topo">
          <h2 className="subtitulo">Ler código de barras</h2>
          <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">
            ✕
          </button>
        </div>

        {mensagemIndisponivel ? (
          <p className="caption">{mensagemIndisponivel}</p>
        ) : (
          <div className="camera">
            <video ref={videoRef} muted playsInline />
            <div className="mira" aria-hidden="true" />
          </div>
        )}

        {erro ? <div className="aviso erro">{erro}</div> : null}

        {!indisponivel && !erro ? (
          <p className="caption">
            Aponte para o código.{' '}
            {temSuporteNativo() ? 'Usando o leitor do navegador.' : 'Usando leitor em JavaScript.'}
          </p>
        ) : null}

        <form
          className="manual"
          onSubmit={(e) => {
            e.preventDefault();
            const codigo = manual.trim();
            if (codigo) {
              aoLer(codigo);
              setManual('');
            }
          }}
        >
          <input
            className="campo"
            inputMode="numeric"
            placeholder="Ou digite o código"
            value={manual}
            onChange={(e) => setManual(e.target.value)}
          />
          <Botao type="submit" variante="secundario" desabilitado={!manual.trim()}>
            Buscar
          </Botao>
        </form>
      </div>
    </div>
  );
}
