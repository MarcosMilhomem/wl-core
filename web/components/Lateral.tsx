'use client';

/**
 * Barra lateral do painel: marca da empresa, navegação e troca de empresa.
 *
 * O critério de pronto da Fase 4 vive aqui: módulo desligado não aparece. A decisão de
 * quais itens mostrar está em lib/navegacao.ts, testada sem montar componente.
 */
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import { iniciais } from '../lib/formato';
import { itemAtivo, itensVisiveis } from '../lib/navegacao';
import { useEmpresa } from '../lib/theme/EmpresaProvider';
import { Icone, type NomeIcone } from './Icone';

export function Lateral() {
  const { marca, empresaAtiva, empresas, modulosAtivos, plataformaAdmin, trocarEmpresa, sair } =
    useEmpresa();
  const caminho = usePathname() ?? '/painel';
  const [trocando, setTrocando] = useState(false);

  const itens = itensVisiveis(modulosAtivos);
  const ativo = itemAtivo(caminho, itens);
  const nome = marca?.nomeExibicao ?? 'Gestão+';

  return (
    <nav className="lateral" aria-label="Navegação principal">
      <div className="lateral-marca">
        {marca?.logoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="marca-quadro" src={marca.logoUrl} alt={nome} />
        ) : (
          <span className="marca-quadro marca-iniciais">{iniciais(nome)}</span>
        )}
        <span className="lateral-nome">{nome}</span>
      </div>

      <ul className="lateral-itens">
        {itens.map((item) => (
          <li key={item.href}>
            <Link
              href={item.href}
              className={`nav-item ${ativo?.href === item.href ? 'ativo' : ''}`}
              aria-current={ativo?.href === item.href ? 'page' : undefined}
            >
              <Icone nome={item.icone as NomeIcone} />
              <span>{item.rotulo}</span>
            </Link>
          </li>
        ))}
      </ul>

      <div className="lateral-rodape">
        {/* O painel do fornecedor só existe para quem administra a plataforma. */}
        {plataformaAdmin ? (
          <Link href="/plataforma" className="nav-item">
            <Icone nome="trocar" />
            <span>Plataforma</span>
          </Link>
        ) : null}

        {empresas.length > 1 ? (
          <div className="troca-empresa">
            <label className="rotulo" htmlFor="empresa">
              Empresa
            </label>
            <select
              id="empresa"
              className="campo"
              value={empresaAtiva?.id ?? ''}
              disabled={trocando}
              onChange={async (e) => {
                setTrocando(true);
                try {
                  // Trocar de empresa emite outro token e reaplica a marca.
                  await trocarEmpresa(e.target.value);
                } finally {
                  setTrocando(false);
                }
              }}
            >
              {empresas.map((empresa) => (
                <option key={empresa.id} value={empresa.id}>
                  {empresa.nome}
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <button type="button" className="nav-item" onClick={sair}>
          <Icone nome="sair" />
          <span>Sair</span>
        </button>
      </div>
    </nav>
  );
}
