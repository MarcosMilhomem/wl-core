'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useEmpresa } from '../lib/theme/EmpresaProvider';

export default function Raiz() {
  const { carregando, token } = useEmpresa();
  const router = useRouter();

  useEffect(() => {
    if (carregando) return;
    router.replace(token ? '/painel' : '/login');
  }, [carregando, token, router]);

  return <div className="carregando">Carregando…</div>;
}
