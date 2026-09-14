'use client';

import { useRouter } from 'next/navigation';
import { usePathname } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';
import { Lateral } from '../../components/Lateral';
import { Aviso } from '../../components/base';
import { rotaBloqueada } from '../../lib/navegacao';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';
import { useExigirSenhaDefinitiva } from '../../lib/useExigirSenhaDefinitiva';

export default function PainelLayout({ children }: { children: ReactNode }) {
  const { carregando, token, modulosAtivos, senhaProvisoria } = useEmpresa();
  const router = useRouter();
  const caminho = usePathname() ?? '/painel';

  useEffect(() => {
    if (!carregando && !token) router.replace('/login');
  }, [carregando, token, router]);
  useExigirSenhaDefinitiva();

  if (carregando) return <div className="carregando">Carregando…</div>;
  if (!token) return null;
  // Evita mostrar a tela real por um instante antes do redirect acontecer.
  if (senhaProvisoria) return null;

  // A navegação já esconde o item; isto cobre quem chegou pela URL direta.
  const bloqueada = rotaBloqueada(caminho, modulosAtivos);

  return (
    <div className="painel">
      <Lateral />
      <main className="conteudo">
        <div className="container">
          {bloqueada ? (
            <Aviso>
              Este módulo não está contratado para a empresa ativa. Fale com o suporte
              para habilitá-lo.
            </Aviso>
          ) : (
            children
          )}
        </div>
      </main>
    </div>
  );
}
