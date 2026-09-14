/**
 * Cliente da API. Um lugar só para montar requisição, anexar token e traduzir erro.
 *
 * O 403 de módulo desligado é tratado como um tipo próprio: a navegação já esconde o
 * que não está contratado, mas uma rota alcançada por URL direta precisa de uma
 * mensagem que faça sentido para quem não sabe o que é `EmpresaModulo`.
 */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export class ErroApi extends Error {
  constructor(
    readonly status: number,
    readonly detalhe: string,
  ) {
    super(detalhe);
    this.name = 'ErroApi';
  }

  /** 403 vindo de módulo não contratado, e não de papel insuficiente. */
  get moduloNaoContratado(): boolean {
    return this.status === 403 && /não contratado/i.test(this.detalhe);
  }
}

type Opcoes = {
  metodo?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  corpo?: unknown;
  token?: string | null;
  busca?: Record<string, string | number | boolean | null | undefined>;
};

function comBusca(caminho: string, busca?: Opcoes['busca']): string {
  if (!busca) return caminho;
  const params = new URLSearchParams();
  for (const [chave, valor] of Object.entries(busca)) {
    if (valor !== null && valor !== undefined && valor !== '') params.set(chave, String(valor));
  }
  const qs = params.toString();
  return qs ? `${caminho}?${qs}` : caminho;
}

export async function api<T>(caminho: string, opcoes: Opcoes = {}): Promise<T> {
  const { metodo = 'GET', corpo, token, busca } = opcoes;

  const resposta = await fetch(`${API_URL}${comBusca(caminho, busca)}`, {
    method: metodo,
    headers: {
      ...(corpo !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
  });

  if (!resposta.ok) {
    // FastAPI responde `detail`; os handlers de domínio respondem `detalhe`.
    let detalhe = resposta.statusText;
    try {
      const corpoErro = await resposta.json();
      detalhe = corpoErro.detail ?? corpoErro.detalhe ?? detalhe;
    } catch {
      // resposta sem JSON: fica com o statusText
    }
    throw new ErroApi(resposta.status, String(detalhe));
  }

  if (resposta.status === 204) return undefined as T;
  return (await resposta.json()) as T;
}
