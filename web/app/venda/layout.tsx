'use client';

/**
 * A venda vive fora de /painel de propósito: nada de menu lateral competindo com a
 * atenção de quem está fechando uma venda.
 *
 * Abaixo de 900px segue a anatomia mobile do design system — quem vende em pé, no
 * balcão, com uma mão. Acima de 900px, catálogo e carrinho lado a lado, usando a
 * largura da tela: quem abre a venda do dashboard, sentado num computador, não está
 * seguindo o hábito "uma mão, em pé" que a moldura de celular pressupõe — encolher a
 * tela pra 430px ali só sobrava tela cinza dos dois lados (ver ADR 0026). O corte é
 * só CSS (`@media (min-width: 900px)` em `globals.css`); a lógica e o estado desta
 * tela são os mesmos nos dois tamanhos.
 */
import { useRouter } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';
import { useExigirSenhaDefinitiva } from '../../lib/useExigirSenhaDefinitiva';

export default function VendaLayout({ children }: { children: ReactNode }) {
  const { carregando, token, modulosAtivos, senhaProvisoria } = useEmpresa();
  const router = useRouter();

  useEffect(() => {
    if (carregando) return;
    if (!token) {
      router.replace('/login');
      return;
    }
    // Sem o módulo de vendas não há o que fazer aqui; a API também recusaria.
    if (!modulosAtivos.has('vendas')) router.replace('/painel');
  }, [carregando, token, modulosAtivos, router]);
  useExigirSenhaDefinitiva();

  if (carregando) return <div className="carregando">Carregando…</div>;
  if (!token) return null;
  if (senhaProvisoria) return null;

  return <div className="tela-mobile">{children}</div>;
}
