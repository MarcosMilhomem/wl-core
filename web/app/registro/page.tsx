'use client';

/**
 * Criação da primeira conta e empresa.
 *
 * Mínimo para destravar o primeiro acesso: sem isto não existe caminho pela web para
 * criar a empresa inicial. O onboarding de verdade — importar catálogo, subir marca,
 * escolher plano — é a Fase 5.
 */
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Aviso, Botao, Campo } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

export default function Registro() {
  const { entrar } = useEmpresa();
  const router = useRouter();
  const [nome, setNome] = useState('');
  const [nomeEmpresa, setNomeEmpresa] = useState('');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    if (senha.length < 8) {
      setErro('A senha precisa de pelo menos 8 caracteres.');
      return;
    }

    setEnviando(true);
    try {
      await api('/auth/registro', {
        metodo: 'POST',
        corpo: { nome, email, senha, nome_empresa: nomeEmpresa },
      });
      // Entra em seguida para que o provider carregue marca e módulos da empresa nova.
      await entrar(email, senha);
      router.replace('/painel');
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível criar a conta.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submeter}>
        <h1 className="titulo">Criar empresa</h1>
        <p className="caption">
          A empresa já nasce com catálogo, PDV, financeiro e documentos ligados.
        </p>

        <Campo rotulo="Nome da empresa" valor={nomeEmpresa} aoMudar={setNomeEmpresa} obrigatorio />
        <Campo rotulo="Seu nome" valor={nome} aoMudar={setNome} obrigatorio />
        <Campo rotulo="E-mail" tipo="email" valor={email} aoMudar={setEmail} obrigatorio />
        <Campo
          rotulo="Senha"
          tipo="password"
          valor={senha}
          aoMudar={setSenha}
          placeholder="mínimo de 8 caracteres"
          obrigatorio
        />

        {erro ? <Aviso>{erro}</Aviso> : null}

        <Botao type="submit" desabilitado={enviando} style={{ width: '100%' }}>
          {enviando ? 'Criando…' : 'Criar empresa'}
        </Botao>

        <p className="caption" style={{ marginTop: 'var(--space-4)', textAlign: 'center' }}>
          Já tem conta? <Link className="link" href="/login">Entrar</Link>
        </p>
      </form>
    </main>
  );
}
