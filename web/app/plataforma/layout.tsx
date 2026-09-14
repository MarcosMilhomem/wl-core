'use client';

/**
 * Painel do fornecedor — separado de /painel de propósito.
 *
 * Aqui não se aplica a marca de nenhum cliente: a área usa o tema padrão do produto.
 * Pintar esta tela com a cor da empresa ativa faria o administrador confundir de quem
 * é o que está vendo.
 */
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';
import { Icone } from '../../components/Icone';
import { BRAND_PADRAO, applyBrand } from '../../lib/theme/applyBrand';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';
import { useExigirSenhaDefinitiva } from '../../lib/useExigirSenhaDefinitiva';

const ITENS = [
  { href: '/plataforma', rotulo: 'Panorama', icone: 'inicio' as const, exato: true },
  { href: '/plataforma/empresas', rotulo: 'Empresas', icone: 'catalogo' as const },
  { href: '/plataforma/cobrancas', rotulo: 'Cobranças', icone: 'financeiro' as const },
  { href: '/plataforma/logs', rotulo: 'Auditoria', icone: 'documentos' as const },
];

export default function PlataformaLayout({ children }: { children: ReactNode }) {
  const { carregando, token, plataformaAdmin, senhaProvisoria, sair } = useEmpresa();
  const router = useRouter();
  const caminho = usePathname() ?? '/plataforma';

  useEffect(() => {
    if (carregando) return;
    if (!token) {
      router.replace('/login');
      return;
    }
    // Quem não administra a plataforma nem chega a ver a tela; a API também recusa.
    if (!plataformaAdmin) router.replace('/painel');
  }, [carregando, token, plataformaAdmin, router]);
  useExigirSenhaDefinitiva();

  // Tema do produto, não do cliente.
  useEffect(() => {
    applyBrand(BRAND_PADRAO);
  }, []);

  if (carregando) return <div className="carregando">Carregando…</div>;
  if (!token || !plataformaAdmin) return null;
  if (senhaProvisoria) return null;

  const ativo = ITENS.filter((i) =>
    i.exato ? caminho === i.href : caminho.startsWith(i.href),
  ).sort((a, b) => b.href.length - a.href.length)[0];

  return (
    <div className="painel">
      <nav className="lateral" aria-label="Navegação da plataforma">
        <div className="lateral-marca">
          <span className="marca-quadro marca-iniciais">G+</span>
          <span className="lateral-nome">Plataforma</span>
        </div>

        <ul className="lateral-itens">
          {ITENS.map((item) => (
            <li key={item.href}>
              <Link
                href={item.href}
                className={`nav-item ${ativo?.href === item.href ? 'ativo' : ''}`}
                aria-current={ativo?.href === item.href ? 'page' : undefined}
              >
                <Icone nome={item.icone} />
                <span>{item.rotulo}</span>
              </Link>
            </li>
          ))}
        </ul>

        <div className="lateral-rodape">
          <Link href="/painel" className="nav-item">
            <Icone nome="trocar" />
            <span>Minha empresa</span>
          </Link>
          <button type="button" className="nav-item" onClick={sair}>
            <Icone nome="sair" />
            <span>Sair</span>
          </button>
        </div>
      </nav>

      <main className="conteudo">
        <div className="container">{children}</div>
      </main>
    </div>
  );
}
