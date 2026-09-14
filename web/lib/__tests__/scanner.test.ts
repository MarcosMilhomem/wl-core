/**
 * Leitor USB de balcão e detecção de ambiente.
 *
 * A leitura por câmera em si não é testável em jsdom (não há vídeo nem
 * `BarcodeDetector`); o que dá para travar aqui é a lógica que distingue uma rajada de
 * leitor da digitação humana, e a decisão de quando nem oferecer a câmera.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { criarEscutaDeLeitorUsb, porqueIndisponivel, temSuporteNativo } from '../scanner';

function tecla(key: string): KeyboardEvent {
  return new KeyboardEvent('keydown', { key });
}

describe('criarEscutaDeLeitorUsb', () => {
  afterEach(() => vi.useRealTimers());

  it('reconhece a rajada de dígitos terminada em Enter', () => {
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c));

    for (const d of '7891000100103') escuta(tecla(d));
    escuta(tecla('Enter'));

    expect(lidos).toEqual(['7891000100103']);
  });

  it('ignora digitação humana: lenta demais entre teclas', () => {
    vi.useFakeTimers();
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c), 50);

    escuta(tecla('1'));
    vi.advanceTimersByTime(400); // pausa de gente digitando
    escuta(tecla('2'));
    escuta(tecla('Enter'));

    // O acumulado reiniciou na pausa; sobrou "2", curto demais para ser código.
    expect(lidos).toEqual([]);
  });

  it('Enter sozinho não dispara nada', () => {
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c));
    escuta(tecla('Enter'));
    expect(lidos).toEqual([]);
  });

  it('sequência curta demais não é código de barras', () => {
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c));
    for (const d of '123') escuta(tecla(d));
    escuta(tecla('Enter'));
    expect(lidos).toEqual([]);
  });

  it('ignora letras no meio da rajada', () => {
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c));
    for (const k of ['7', '8', 'a', '9', '1', 'Shift', '0']) escuta(tecla(k));
    escuta(tecla('Enter'));
    expect(lidos).toEqual(['78910']);
  });

  it('duas leituras seguidas funcionam', () => {
    const lidos: string[] = [];
    const escuta = criarEscutaDeLeitorUsb((c) => lidos.push(c));

    for (const d of '1111111') escuta(tecla(d));
    escuta(tecla('Enter'));
    for (const d of '2222222') escuta(tecla(d));
    escuta(tecla('Enter'));

    expect(lidos).toEqual(['1111111', '2222222']);
  });
});

describe('porqueIndisponivel', () => {
  it('acusa contexto inseguro', () => {
    // Celular acessando o dev server por IP: o navegador bloqueia a câmera.
    const original = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
    Object.defineProperty(window, 'isSecureContext', { value: false, configurable: true });
    expect(porqueIndisponivel()).toBe('inseguro');
    if (original) Object.defineProperty(window, 'isSecureContext', original);
  });

  it('acusa ausência de getUserMedia', () => {
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true });
    expect(porqueIndisponivel()).toBe('sem-api'); // jsdom não implementa mediaDevices
  });
});

describe('temSuporteNativo', () => {
  it('é falso sem BarcodeDetector e verdadeiro com ele', () => {
    expect(temSuporteNativo()).toBe(false);

    // @ts-expect-error — simula o Chrome/Android, que tem a API nativa
    window.BarcodeDetector = function () {};
    expect(temSuporteNativo()).toBe(true);
    delete window.BarcodeDetector;
  });
});
