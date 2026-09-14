'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Aviso, Botao, Campo } from '../../components/base';
import { ErroApi } from '../../lib/api';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

export default function Login() {
  const { entrar, token, carregando } = useEmpresa();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (!carregando && token) router.replace('/painel');
  }, [carregando, token, router]);

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email, senha);
      router.replace('/painel');
    } catch (falha) {
      // Credencial errada não merece jargão: a mensagem da API já é a certa.
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível entrar.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submeter}>
        <h1 className="titulo">Gestão+</h1>
        <p className="caption">Entre para acessar o painel da sua empresa.</p>

        <Campo rotulo="E-mail" tipo="email" valor={email} aoMudar={setEmail} obrigatorio />
        <Campo rotulo="Senha" tipo="password" valor={senha} aoMudar={setSenha} obrigatorio />

        {erro ? <Aviso>{erro}</Aviso> : null}

        <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
          {enviando ? 'Entrando…' : 'Entrar'}
        </Botao>

        <p className="caption" style={{ marginTop: 'var(--space-4)', textAlign: 'center' }}>
          Primeira vez? <Link className="link" href="/registro">Criar empresa</Link>
        </p>
      </form>
    </main>
  );
}
