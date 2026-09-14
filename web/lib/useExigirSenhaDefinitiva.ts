'use client';

/**
 * Redireciona para /trocar-senha enquanto a conta usar a senha provisória do
 * onboarding. Usado pelos três layouts que protegem área autenticada — painel,
 * plataforma e venda — para que a regra não se dessincronize entre eles.
 *
 * Não bloqueia a própria tela de troca de senha nem o login: `useEmpresa` já garante
 * que só existe `senhaProvisoria: true` com uma sessão válida.
 */
import { usePathname, useRouter } from 'next/navigation';
import { useEffect } from 'react';
import { useEmpresa } from './theme/EmpresaProvider';

const ISENTAS = new Set(['/trocar-senha', '/login']);

export function useExigirSenhaDefinitiva(): void {
  const { carregando, senhaProvisoria } = useEmpresa();
  const router = useRouter();
  const caminho = usePathname() ?? '';

  useEffect(() => {
    if (carregando || !senhaProvisoria || ISENTAS.has(caminho)) return;
    router.replace(`/trocar-senha?voltar=${encodeURIComponent(caminho)}`);
  }, [carregando, senhaProvisoria, caminho, router]);
}
