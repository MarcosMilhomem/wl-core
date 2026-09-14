'use client';

/**
 * Onboarding de cliente novo.
 *
 * O critério de pronto da Fase 5 é "do zero ao primeiro uso em menos de 30 minutos, sem
 * tocar em código" — por isso um formulário só, e não um assistente de várias etapas.
 */
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Aviso, Botao, Campo, Rotulo, TituloPagina } from '../../../../components/base';
import { ErroApi, api } from '../../../../lib/api';
import { brl, iniciais } from '../../../../lib/formato';
import { filtrarInteiro, formatarMoedaAoSair, moedaParaApi } from '../../../../lib/numero';
import {
  NOME_MODULO,
  ROTULO_SITUACAO,
  type Situacao,
  TODOS_MODULOS,
} from '../../../../lib/plataforma';
import { useEmpresa } from '../../../../lib/theme/EmpresaProvider';

type Plano = { id: string; nome: string; mensalidade: string; setup: string; modulos: string[] };

export default function NovoCliente() {
  const { token } = useEmpresa();
  const router = useRouter();

  const [nomeEmpresa, setNomeEmpresa] = useState('');
  const [documento, setDocumento] = useState('');
  const [nomeResponsavel, setNomeResponsavel] = useState('');
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [accent, setAccent] = useState('#0b7077');
  const [logo, setLogo] = useState('');
  const [planoId, setPlanoId] = useState('');
  const [mensalidade, setMensalidade] = useState('');
  const [diaVencimento, setDiaVencimento] = useState('10');
  const [situacao, setSituacao] = useState<Situacao>('TESTE');
  const [modulos, setModulos] = useState<string[]>([...TODOS_MODULOS]);

  const [planos, setPlanos] = useState<Plano[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (!token) return;
    api<Plano[]>('/plataforma/planos', { token })
      .then(setPlanos)
      .catch(() => setPlanos([]));
  }, [token]);

  // Escolher um plano sugere os módulos dele — o operador ainda pode ajustar.
  useEffect(() => {
    const plano = planos.find((p) => p.id === planoId);
    if (plano) {
      setModulos(plano.modulos);
      setMensalidade(formatarMoedaAoSair(plano.mensalidade));
    }
  }, [planoId, planos]);

  function alternarModulo(modulo: string) {
    setModulos((atual) =>
      atual.includes(modulo) ? atual.filter((m) => m !== modulo) : [...atual, modulo],
    );
  }

  async function submeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    if (senha.length < 8) {
      setErro('A senha provisória precisa de pelo menos 8 caracteres.');
      return;
    }

    setEnviando(true);
    try {
      const criada = await api<{ empresa_id: string }>('/plataforma/empresas', {
        metodo: 'POST',
        token,
        corpo: {
          nome_empresa: nomeEmpresa,
          documento: documento || null,
          nome_responsavel: nomeResponsavel,
          email_responsavel: email,
          senha_provisoria: senha,
          brand_accent: accent,
          logo_url: logo || null,
          plano_id: planoId || null,
          mensalidade: mensalidade.trim() ? moedaParaApi(mensalidade) : null,
          dia_vencimento: Number(diaVencimento),
          modulos,
          situacao,
        },
      });
      router.replace(`/plataforma/empresas/${criada.empresa_id}`);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível criar o cliente.');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <>
      <TituloPagina
        titulo="Novo cliente"
        acao={
          <Link className="botao secundario" href="/plataforma/empresas">
            Voltar
          </Link>
        }
      />

      {erro ? <Aviso>{erro}</Aviso> : null}

      <form onSubmit={submeter}>
        <div className="grade-dupla">
          <section className="card">
            <Rotulo>Empresa</Rotulo>
            <Campo rotulo="Nome da empresa" valor={nomeEmpresa} aoMudar={setNomeEmpresa} obrigatorio />
            <Campo rotulo="CNPJ ou CPF" valor={documento} aoMudar={setDocumento} />

            <Rotulo>Responsável</Rotulo>
            <p className="caption">
              Esta pessoa entra como PROPRIETARIO e recebe a senha provisória.
            </p>
            <Campo rotulo="Nome" valor={nomeResponsavel} aoMudar={setNomeResponsavel} obrigatorio />
            <Campo rotulo="E-mail" tipo="email" valor={email} aoMudar={setEmail} obrigatorio />
            <Campo
              rotulo="Senha provisória"
              valor={senha}
              aoMudar={setSenha}
              placeholder="mínimo de 8 caracteres"
              obrigatorio
            />
          </section>

          <div>
            <section className="card">
              <Rotulo>Marca do cliente</Rotulo>
              <div className="previa-cabecalho" style={{ background: accent }}>
                {logo ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img className="marca-quadro" src={logo} alt={nomeEmpresa} />
                ) : (
                  <span className="marca-quadro marca-iniciais">
                    {iniciais(nomeEmpresa || '?')}
                  </span>
                )}
                <span className="previa-nome">{nomeEmpresa || 'Nome da empresa'}</span>
              </div>
              <div className="grade-cores">
                <label className="campo-bloco">
                  <span className="rotulo">Cor da marca</span>
                  <input
                    className="campo-cor"
                    type="color"
                    value={accent}
                    onChange={(e) => setAccent(e.target.value)}
                  />
                </label>
                <div />
              </div>
              <Campo rotulo="URL da logo" valor={logo} aoMudar={setLogo} placeholder="https://…" />
            </section>

            <section className="card" style={{ marginTop: 'var(--space-5)' }}>
              <Rotulo>Contrato</Rotulo>
              <label className="campo-bloco">
                <span className="rotulo">Plano</span>
                <select
                  className="campo"
                  value={planoId}
                  onChange={(e) => setPlanoId(e.target.value)}
                >
                  <option value="">Sem contrato por enquanto</option>
                  {planos.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.nome} — {brl(p.mensalidade)}/mês
                    </option>
                  ))}
                </select>
              </label>

              <div className="grade-cores">
                <Campo
                  rotulo="Mensalidade acordada"
                  valor={mensalidade}
                  inputMode="decimal"
                  aoMudar={setMensalidade}
                  aoSair={(v) => setMensalidade(formatarMoedaAoSair(v))}
                  placeholder="usa a do plano"
                />
                <Campo
                  rotulo="Dia de vencimento"
                  valor={diaVencimento}
                  inputMode="numeric"
                  aoMudar={(v) => setDiaVencimento(filtrarInteiro(v))}
                />
              </div>

              <label className="campo-bloco">
                <span className="rotulo">Situação inicial</span>
                <select
                  className="campo"
                  value={situacao}
                  onChange={(e) => setSituacao(e.target.value as Situacao)}
                >
                  <option value="TESTE">{ROTULO_SITUACAO.TESTE} — não gera cobrança</option>
                  <option value="ATIVA">{ROTULO_SITUACAO.ATIVA} — entra no faturamento</option>
                </select>
              </label>

              <Rotulo>Módulos contratados</Rotulo>
              <ul className="lista-modulos">
                {TODOS_MODULOS.map((m) => (
                  <li key={m}>
                    <span>{NOME_MODULO[m]}</span>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={modulos.includes(m)}
                      aria-label={NOME_MODULO[m]}
                      className={`interruptor ${modulos.includes(m) ? 'ligado' : ''}`}
                      onClick={() => alternarModulo(m)}
                    >
                      <span className="pino" />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </div>

        <div style={{ marginTop: 'var(--space-5)' }}>
          <Botao type="submit" desabilitado={enviando}>
            {enviando ? 'Criando…' : 'Criar cliente'}
          </Botao>
        </div>
      </form>
    </>
  );
}
