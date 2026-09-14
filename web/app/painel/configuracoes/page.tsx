'use client';

/**
 * Configuração da marca e dos módulos.
 *
 * O critério de pronto da Fase 4 é visível aqui: mudar a cor aplica o tema na hora,
 * em toda a interface, sem deploy — é uma linha de banco virando custom property.
 * O preview usa `applyBrand` de verdade, não uma imitação, para que o que se vê
 * enquanto escolhe seja exatamente o que fica depois de salvar.
 */
import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { Aviso, Botao, Campo, Rotulo, TituloPagina } from '../../../components/base';
import { ErroApi, api } from '../../../lib/api';
import { iniciais } from '../../../lib/formato';
import { applyBrand, brandValido } from '../../../lib/theme/applyBrand';
import { useEmpresa } from '../../../lib/theme/EmpresaProvider';

type RespostaMarca = {
  nome_exibicao: string;
  logo_url: string | null;
  brand_accent: string;
  brand_accent_soft: string;
  brand_on_accent: string;
};

type Modulo = { modulo: string; ativo: boolean };

const NOMES_MODULO: Record<string, string> = {
  catalogo: 'Catálogo',
  vendas: 'PDV e vendas',
  financeiro: 'Financeiro',
  documentos: 'Documentos',
};

/** Fundo claro derivado do accent, para o `--brand-accent-soft`. */
function suavizar(hex: string): string {
  const limpo = hex.replace('#', '');
  const cheio =
    limpo.length === 3
      ? limpo
          .split('')
          .map((c) => c + c)
          .join('')
      : limpo;
  const canais = [0, 2, 4].map((i) => parseInt(cheio.slice(i, i + 2), 16));
  // 88% de branco: claro o bastante para ser fundo, com o matiz ainda reconhecível.
  const misturado = canais.map((c) => Math.round(c + (255 - c) * 0.88));
  return `#${misturado.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

export default function Configuracoes() {
  const { token, marca, aplicarMarca, recarregar, empresaAtiva } = useEmpresa();

  const [nome, setNome] = useState('');
  const [logo, setLogo] = useState('');
  const [accent, setAccent] = useState('#0b7077');
  const [onAccent, setOnAccent] = useState('#ffffff');
  const [modulos, setModulos] = useState<Modulo[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (!marca) return;
    setNome(marca.nomeExibicao);
    setLogo(marca.logoUrl ?? '');
    setAccent(marca.accent);
    setOnAccent(marca.onAccent);
  }, [marca]);

  useEffect(() => {
    if (!token) return;
    api<Modulo[]>('/whitelabel/modulos', { token })
      .then(setModulos)
      .catch((f) => setErro(f instanceof ErroApi ? f.detalhe : 'Não foi possível carregar.'));
  }, [token]);

  // Prévia ao vivo: a interface inteira já muda enquanto o usuário escolhe.
  useEffect(() => {
    applyBrand(brandValido({ accent, accentSoft: suavizar(accent), onAccent }));
  }, [accent, onAccent]);

  const salvar = useCallback(async () => {
    if (!token) return;
    setSalvando(true);
    setErro(null);
    setOk(null);
    try {
      const salva = await api<RespostaMarca>('/whitelabel/marca', {
        metodo: 'PUT',
        token,
        corpo: {
          nome_exibicao: nome,
          logo_url: logo || null,
          brand_accent: accent,
          brand_accent_soft: suavizar(accent),
          brand_on_accent: onAccent,
        },
      });
      aplicarMarca({
        nomeExibicao: salva.nome_exibicao,
        logoUrl: salva.logo_url,
        accent: salva.brand_accent,
        accentSoft: salva.brand_accent_soft,
        onAccent: salva.brand_on_accent,
      });
      setOk('Marca atualizada. A mudança já vale para toda a interface e para os PDFs.');
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.detalhe : 'Não foi possível salvar.');
    } finally {
      setSalvando(false);
    }
  }, [token, nome, logo, accent, onAccent, aplicarMarca]);

  const alternarModulo = useCallback(
    async (modulo: string, ativo: boolean) => {
      if (!token) return;
      setErro(null);
      try {
        await api(`/whitelabel/modulos/${modulo}`, { metodo: 'PUT', token, corpo: { ativo } });
        setModulos((atual) =>
          atual.map((m) => (m.modulo === modulo ? { ...m, ativo } : m)),
        );
        // Recarrega o contexto: a navegação precisa refletir a mudança na hora.
        await recarregar();
      } catch (falha) {
        setErro(
          falha instanceof ErroApi
            ? falha.detalhe
            : 'Não foi possível alterar o módulo.',
        );
      }
    },
    [token, recarregar],
  );

  const podeEditar = empresaAtiva?.papel === 'PROPRIETARIO' || empresaAtiva?.papel === 'ADMIN';
  const soProprietario = empresaAtiva?.papel === 'PROPRIETARIO';

  return (
    <>
      <TituloPagina titulo="Configurações" />

      <section className="card">
        <Rotulo>Conta</Rotulo>
        <p className="caption">Sua senha de acesso a esta conta.</p>
        <Link className="botao secundario" href="/trocar-senha">
          Trocar senha
        </Link>
      </section>
      {erro ? <Aviso>{erro}</Aviso> : null}
      {ok ? <Aviso tom="info">{ok}</Aviso> : null}

      <div className="grade-dupla">
        <section className="card">
          <Rotulo>Marca</Rotulo>
          <p className="caption">
            Estes são os únicos valores que mudam entre empresas. Tipografia, espaçamento
            e cores de estado são iguais para todos os clientes.
          </p>

          <Campo rotulo="Nome de exibição" valor={nome} aoMudar={setNome} />
          <Campo
            rotulo="URL da logo"
            valor={logo}
            aoMudar={setLogo}
            placeholder="https://… (deixe vazio para usar as iniciais)"
          />

          <div className="grade-cores">
            <label className="campo-bloco">
              <span className="rotulo">Cor da marca</span>
              <input
                className="campo-cor"
                type="color"
                value={accent}
                onChange={(e) => setAccent(e.target.value)}
              />
              <span className="caption mono">{accent}</span>
            </label>
            <label className="campo-bloco">
              <span className="rotulo">Cor sobre a marca</span>
              <input
                className="campo-cor"
                type="color"
                value={onAccent}
                onChange={(e) => setOnAccent(e.target.value)}
              />
              <span className="caption mono">{onAccent}</span>
            </label>
          </div>

          <Botao onClick={salvar} desabilitado={!podeEditar || salvando}>
            {salvando ? 'Salvando…' : 'Salvar marca'}
          </Botao>
          {!podeEditar ? (
            <p className="caption">Seu papel não permite editar a marca.</p>
          ) : null}
        </section>

        <div>
          <section className="card">
            <Rotulo>Prévia</Rotulo>
            <div className="previa-cabecalho">
              {logo ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img className="marca-quadro" src={logo} alt={nome} />
              ) : (
                <span className="marca-quadro marca-iniciais">{iniciais(nome || '?')}</span>
              )}
              <span className="previa-nome">{nome || 'Sua empresa'}</span>
            </div>
            <p className="caption">
              É assim que a marca aparece no topo do app, na lateral e no cabeçalho dos
              documentos em PDF.
            </p>
          </section>

          <section className="card" style={{ marginTop: 'var(--space-5)' }}>
            <Rotulo>Módulos contratados</Rotulo>
            <p className="caption">
              Módulo desligado some da navegação e a API recusa o acesso.
            </p>
            <ul className="lista-modulos">
              {modulos.map((m) => (
                <li key={m.modulo}>
                  <span>{NOMES_MODULO[m.modulo] ?? m.modulo}</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={m.ativo}
                    aria-label={NOMES_MODULO[m.modulo] ?? m.modulo}
                    disabled={!soProprietario}
                    className={`interruptor ${m.ativo ? 'ligado' : ''}`}
                    onClick={() => alternarModulo(m.modulo, !m.ativo)}
                  >
                    <span className="pino" />
                  </button>
                </li>
              ))}
            </ul>
            {!soProprietario ? (
              <p className="caption">Só o proprietário altera módulos.</p>
            ) : null}
          </section>
        </div>
      </div>
    </>
  );
}
