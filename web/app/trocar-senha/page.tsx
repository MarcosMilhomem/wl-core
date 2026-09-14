'use client';

/**
 * Troca de senha — obrigatória quando a atual é a provisória do onboarding.
 *
 * Uma "provisória" que nunca é trocada é uma senha conhecida por terceiros: o
 * fornecedor viu (ou digitou) essa senha para entregar ao cliente. Esta tela é o
 * único lugar acessível enquanto `senhaProvisoria` for true — ver TrocaSenhaGate.
 */
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { Aviso, Botao, Campo } from '../../components/base';
import { ErroApi, api } from '../../lib/api';
import { validarTrocaSenha } from '../../lib/senha';
import { useEmpresa } from '../../lib/theme/EmpresaProvider';

/**
 * `useSearchParams` exige um limite de Suspense no App Router — sem ele, o Next
 * falha ao pré-renderizar a página em build estático. O parâmetro `voltar` só importa
 * depois de montar no navegador, então o fallback nunca chega a aparecer de verdade.
 */
export default function TrocarSenhaPagina() {
  return (
    <Suspense fallback={<div className="carregando">Carregando…</div>}>
      <TrocarSenha />
    </Suspense>
  );
}

function TrocarSenha() {
  const { token, senhaProvisoria, marcarSenhaTrocada, sair } = useEmpresa();
  const router = useRouter();
  const params = useSearchParams();
  const obrigatoria = senhaProvisoria;

  const [senhaAtual, setSenhaAtual] = useState('');
  const [senhaNova, setSenhaNova] = useState('');
  const [confirmacao, setConfirmacao] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  const [enviando, setEnviando] = useState(false);

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    const problemas = validarTrocaSenha(senhaAtual, senhaNova, confirmacao);
    if (problemas.length > 0) {
      setErro(problemas[0].mensagem);
      return;
    }

    setEnviando(true);
    try {
      await api('/auth/senha', {
        metodo: 'PUT',
        token,
        corpo: { senha_atual: senhaAtual, senha_nova: senhaNova },
      });
      marcarSenhaTrocada();
      setOk(true);
      setTimeout(() => router.replace(params.get('voltar') || '/painel'), 900);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível trocar a senha.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submeter}>
        <h1 className="titulo">Trocar senha</h1>

        {obrigatoria ? (
          <p className="caption">
            Você está usando a senha provisória entregue no cadastro. Escolha uma senha
            só sua antes de continuar.
          </p>
        ) : (
          <p className="caption">Escolha uma nova senha para a sua conta.</p>
        )}

        <Campo
          rotulo="Senha atual"
          tipo="password"
          valor={senhaAtual}
          aoMudar={setSenhaAtual}
          obrigatorio
        />
        <Campo
          rotulo="Nova senha"
          tipo="password"
          valor={senhaNova}
          aoMudar={setSenhaNova}
          placeholder="mínimo de 8 caracteres"
          obrigatorio
        />
        <Campo
          rotulo="Confirmar nova senha"
          tipo="password"
          valor={confirmacao}
          aoMudar={setConfirmacao}
          obrigatorio
        />

        {erro ? <Aviso>{erro}</Aviso> : null}
        {ok ? <Aviso tom="info">Senha alterada. Entrando…</Aviso> : null}

        <Botao type="submit" desabilitado={enviando || ok} style={{ width: '100%' }}>
          {enviando ? 'Trocando…' : 'Trocar senha'}
        </Botao>

        {!obrigatoria ? (
          <button
            type="button"
            className="botao secundario"
            style={{ width: '100%', marginTop: 'var(--space-3)' }}
            onClick={() => router.back()}
          >
            Cancelar
          </button>
        ) : (
          <button
            type="button"
            className="botao secundario"
            style={{ width: '100%', marginTop: 'var(--space-3)' }}
            onClick={sair}
          >
            Sair
          </button>
        )}
      </form>
    </main>
  );
}
