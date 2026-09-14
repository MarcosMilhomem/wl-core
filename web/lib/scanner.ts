/**
 * Leitura de código de barras pela câmera.
 *
 * O roadmap trata isto como o ponto de validação técnica do projeto — "avaliar nativo
 * só depois de validar a câmera/leitor". Por isso duas implementações:
 *
 * 1. `BarcodeDetector`, nativo do navegador. Rápido, sem peso de bundle, disponível no
 *    Chrome/Android — que é o aparelho da maioria dos balcões no Brasil.
 * 2. ZXing, em JavaScript. Mais pesado e mais lento, mas funciona no Safari do iPhone,
 *    onde o `BarcodeDetector` não existe.
 *
 * A escolha é feita em runtime. Quem chama não sabe qual está em uso.
 *
 * A câmera exige HTTPS (ou localhost). Num celular acessando o dev server por IP, o
 * navegador bloqueia — daí a digitação manual continuar sendo caminho de primeira
 * classe na tela, não um fallback escondido.
 */

/** Formatos de código de barras de produto. QR entra porque alguns catálogos usam. */
const FORMATOS = ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'itf', 'qr_code'];

export type ResultadoLeitura = { codigo: string; formato: string };
export type PararLeitura = () => void;

type BarcodeDetectorLike = {
  detect: (fonte: CanvasImageSource) => Promise<{ rawValue: string; format: string }[]>;
};

declare global {
  interface Window {
    BarcodeDetector?: {
      new (opcoes?: { formats?: string[] }): BarcodeDetectorLike;
      getSupportedFormats?: () => Promise<string[]>;
    };
  }
}

export function temSuporteNativo(): boolean {
  return typeof window !== 'undefined' && typeof window.BarcodeDetector === 'function';
}

export function cameraDisponivel(): boolean {
  return (
    typeof navigator !== 'undefined' &&
    typeof navigator.mediaDevices?.getUserMedia === 'function' &&
    // getUserMedia só existe em contexto seguro; checar antes evita um erro críptico.
    (typeof window === 'undefined' || window.isSecureContext)
  );
}

export type MotivoIndisponivel = 'sem-api' | 'inseguro' | null;

export function porqueIndisponivel(): MotivoIndisponivel {
  if (typeof navigator === 'undefined') return 'sem-api';
  if (typeof window !== 'undefined' && !window.isSecureContext) return 'inseguro';
  if (typeof navigator.mediaDevices?.getUserMedia !== 'function') return 'sem-api';
  return null;
}

async function abrirCamera(video: HTMLVideoElement): Promise<MediaStream> {
  const stream = await navigator.mediaDevices.getUserMedia({
    // `environment` é a câmera traseira — a que aponta para o produto.
    video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } },
    audio: false,
  });
  video.srcObject = stream;
  video.setAttribute('playsinline', 'true'); // sem isto o iOS abre em tela cheia
  await video.play();
  return stream;
}

/**
 * Liga a câmera e chama `aoLer` a cada código reconhecido.
 * Devolve a função que desliga tudo — chamá-la é obrigatório, senão a luz da câmera
 * fica acesa depois que a tela fecha.
 */
export async function iniciarLeitura(
  video: HTMLVideoElement,
  aoLer: (resultado: ResultadoLeitura) => void,
  aoFalhar?: (erro: unknown) => void,
): Promise<PararLeitura> {
  let ativo = true;
  let stream: MediaStream | null = null;
  let pararMotor: PararLeitura = () => {};

  try {
    stream = await abrirCamera(video);
  } catch (erro) {
    aoFalhar?.(erro);
    return () => {};
  }

  const desligar = () => {
    ativo = false;
    pararMotor();
    stream?.getTracks().forEach((t) => t.stop());
    video.srcObject = null;
  };

  if (temSuporteNativo()) {
    const detector = new window.BarcodeDetector!({ formats: FORMATOS });
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { willReadFrequently: true });

    const tick = async () => {
      if (!ativo) return;
      try {
        if (video.videoWidth > 0 && ctx) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          ctx.drawImage(video, 0, 0);
          const achados = await detector.detect(canvas);
          if (achados.length > 0 && ativo) {
            aoLer({ codigo: achados[0].rawValue, formato: achados[0].format });
          }
        }
      } catch {
        // Quadro ruim (desfoque, movimento) não é erro: o próximo resolve.
      }
      if (ativo) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    return desligar;
  }

  // Sem API nativa: ZXing. Carregado sob demanda para não pesar no bundle de quem
  // nunca abre o leitor.
  try {
    const { BrowserMultiFormatReader } = await import('@zxing/browser');
    const leitor = new BrowserMultiFormatReader();
    const controles = await leitor.decodeFromVideoElement(video, (resultado) => {
      if (resultado && ativo) {
        aoLer({ codigo: resultado.getText(), formato: String(resultado.getBarcodeFormat()) });
      }
    });
    pararMotor = () => controles.stop();
  } catch (erro) {
    aoFalhar?.(erro);
    desligar();
    return () => {};
  }

  return desligar;
}

/**
 * Um leitor USB de código de barras se comporta como teclado: digita os dígitos muito
 * rápido e termina com Enter. Isto distingue essa rajada da digitação humana.
 *
 * Vale para o balcão com leitor de mesa, onde não há câmera envolvida.
 */
export function criarEscutaDeLeitorUsb(
  aoLer: (codigo: string) => void,
  intervaloMaximoMs = 50,
): (evento: KeyboardEvent) => void {
  let acumulado = '';
  let ultimo = 0;

  return (evento: KeyboardEvent) => {
    const agora = Date.now();
    if (agora - ultimo > intervaloMaximoMs) acumulado = '';
    ultimo = agora;

    if (evento.key === 'Enter') {
      // Menos de 4 dígitos não é código de barras; é alguém apertando Enter.
      if (acumulado.length >= 4) {
        aoLer(acumulado);
        acumulado = '';
      }
      return;
    }
    if (/^[0-9]$/.test(evento.key)) acumulado += evento.key;
  };
}
