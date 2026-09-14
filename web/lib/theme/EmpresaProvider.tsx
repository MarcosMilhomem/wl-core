'use client';

/**
 * Sessão, empresa ativa e marca aplicada em runtime.
 *
 * Trocar de empresa aqui é uma linha de banco virando três custom properties — sem
 * deploy, sem rebuild. O tenant vive no token (ADR 0001), então trocar de empresa
 * significa pedir outro token, não mudar um header.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { api } from '../api';
import { type Brand, BRAND_PADRAO, applyBrand } from './applyBrand';

export type Empresa = { id: string; nome: string; papel: string };

export type Marca = Brand & { nomeExibicao: string; logoUrl: string | null };

type RespostaToken = {
  access_token: string;
  empresa_ativa: Empresa | null;
  empresas: Empresa[];
  plataforma_admin?: boolean;
};

type RespostaMarca = {
  nome_exibicao: string;
  logo_url: string | null;
  brand_accent: string;
  brand_accent_soft: string;
  brand_on_accent: string;
};

type Ctx = {
  carregando: boolean;
  token: string | null;
  /** Administra o parque de empresas, não uma empresa. Abre /plataforma. */
  plataformaAdmin: boolean;
  /** Senha entregue pelo fornecedor no onboarding, ainda não trocada. */
  senhaProvisoria: boolean;
  empresaAtiva: Empresa | null;
  empresas: Empresa[];
  marca: Marca | null;
  modulosAtivos: Set<string>;
  entrar: (email: string, senha: string) => Promise<void>;
  sair: () => void;
  trocarEmpresa: (empresaId: string) => Promise<void>;
  aplicarMarca: (marca: Marca) => void;
  recarregar: () => Promise<void>;
  /** Chamado pela tela de troca de senha, depois da API confirmar. */
  marcarSenhaTrocada: () => void;
};

const EmpresaContext = createContext<Ctx | null>(null);
const CHAVE = 'gestao-plus:token';

/** O token vive no localStorage; um storage bloqueado não pode derrubar o app. */
function lerToken(): string | null {
  try {
    return localStorage.getItem(CHAVE);
  } catch {
    return null;
  }
}

function gravarToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(CHAVE, token);
    else localStorage.removeItem(CHAVE);
  } catch {
    // sessão só na memória: funciona até recarregar a página
  }
}

/**
 * Le o claim `plat` do token sem verificar assinatura.
 *
 * Serve so para decidir o que desenhar: quem decide o acesso e a API, que confere a
 * assinatura do token E a flag no banco. Um token adulterado aqui mostraria um menu
 * que nao abre nada.
 */
function lerClaimPlataforma(token: string): boolean {
  try {
    const [, corpo] = token.split('.');
    const json = JSON.parse(atob(corpo.replace(/-/g, '+').replace(/_/g, '/')));
    return Boolean(json.plat);
  } catch {
    return false;
  }
}

function paraMarca(dados: RespostaMarca): Marca {
  return {
    nomeExibicao: dados.nome_exibicao,
    logoUrl: dados.logo_url,
    accent: dados.brand_accent,
    accentSoft: dados.brand_accent_soft,
    onAccent: dados.brand_on_accent,
  };
}

export function EmpresaProvider({ children }: { children: ReactNode }) {
  const [carregando, setCarregando] = useState(true);
  const [token, setToken] = useState<string | null>(null);
  const [plataformaAdmin, setPlataformaAdmin] = useState(false);
  const [empresaAtiva, setEmpresaAtiva] = useState<Empresa | null>(null);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [marca, setMarca] = useState<Marca | null>(null);
  const [modulosAtivos, setModulosAtivos] = useState<Set<string>>(new Set());
  const [senhaProvisoria, setSenhaProvisoria] = useState(false);

  const aplicarMarca = useCallback((nova: Marca) => {
    applyBrand(nova);
    setMarca(nova);
  }, []);

  const carregarContexto = useCallback(
    async (t: string) => {
      const [dadosMarca, modulos, me] = await Promise.all([
        api<RespostaMarca>('/whitelabel/marca', { token: t }),
        api<{ modulo: string; ativo: boolean }[]>('/whitelabel/modulos', { token: t }),
        api<{ senha_provisoria: boolean }>('/auth/me', { token: t }),
      ]);
      aplicarMarca(paraMarca(dadosMarca));
      setModulosAtivos(new Set(modulos.filter((m) => m.ativo).map((m) => m.modulo)));
      setSenhaProvisoria(me.senha_provisoria);
    },
    [aplicarMarca],
  );

  const marcarSenhaTrocada = useCallback(() => setSenhaProvisoria(false), []);

  const aplicarSessao = useCallback(
    async (dados: RespostaToken) => {
      gravarToken(dados.access_token);
      setToken(dados.access_token);
      setPlataformaAdmin(Boolean(dados.plataforma_admin));
      setEmpresaAtiva(dados.empresa_ativa);
      setEmpresas(dados.empresas);
      await carregarContexto(dados.access_token);
    },
    [carregarContexto],
  );

  // Restaura a sessão ao abrir. Token expirado cai fora em silêncio: a tela de login
  // é a resposta certa, não uma mensagem de erro que o usuário não pode resolver.
  useEffect(() => {
    const salvo = lerToken();
    if (!salvo) {
      applyBrand(BRAND_PADRAO);
      setCarregando(false);
      return;
    }
    setToken(salvo);
    // O claim de plataforma vem do proprio token: ler dele evita mais uma chamada
    // so para redesenhar a navegacao na volta da sessao.
    setPlataformaAdmin(lerClaimPlataforma(salvo));
    carregarContexto(salvo)
      .catch(() => {
        gravarToken(null);
        setToken(null);
        setPlataformaAdmin(false);
        applyBrand(BRAND_PADRAO);
      })
      .finally(() => setCarregando(false));
  }, [carregarContexto]);

  const entrar = useCallback(
    async (email: string, senha: string) => {
      const dados = await api<RespostaToken>('/auth/login', {
        metodo: 'POST',
        corpo: { email, senha },
      });
      await aplicarSessao(dados);
    },
    [aplicarSessao],
  );

  const sair = useCallback(() => {
    gravarToken(null);
    setToken(null);
    setPlataformaAdmin(false);
    setSenhaProvisoria(false);
    setEmpresaAtiva(null);
    setEmpresas([]);
    setMarca(null);
    setModulosAtivos(new Set());
    applyBrand(BRAND_PADRAO);
  }, []);

  const trocarEmpresa = useCallback(
    async (empresaId: string) => {
      const dados = await api<RespostaToken>('/auth/empresa-ativa', {
        metodo: 'POST',
        corpo: { empresa_id: empresaId },
        token,
      });
      await aplicarSessao(dados);
    },
    [token, aplicarSessao],
  );

  const recarregar = useCallback(async () => {
    if (token) await carregarContexto(token);
  }, [token, carregarContexto]);

  const valor = useMemo(
    () => ({
      carregando,
      token,
      plataformaAdmin,
      senhaProvisoria,
      empresaAtiva,
      empresas,
      marca,
      modulosAtivos,
      entrar,
      sair,
      trocarEmpresa,
      aplicarMarca,
      recarregar,
      marcarSenhaTrocada,
    }),
    [
      carregando,
      token,
      plataformaAdmin,
      senhaProvisoria,
      empresaAtiva,
      empresas,
      marca,
      modulosAtivos,
      entrar,
      sair,
      trocarEmpresa,
      aplicarMarca,
      recarregar,
      marcarSenhaTrocada,
    ],
  );

  return <EmpresaContext.Provider value={valor}>{children}</EmpresaContext.Provider>;
}

export function useEmpresa(): Ctx {
  const ctx = useContext(EmpresaContext);
  if (!ctx) throw new Error('useEmpresa fora de EmpresaProvider');
  return ctx;
}

/** A navegação e as telas perguntam aqui antes de renderizar. */
export function useModuloAtivo(nome: string): boolean {
  return useEmpresa().modulosAtivos.has(nome);
}
