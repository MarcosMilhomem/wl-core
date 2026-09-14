/**
 * Ícones SVG inline, traço 2, grade 24, linecap redondo — como manda o design system.
 * Nunca emoji, nunca fonte de ícone.
 */
export type NomeIcone =
  | 'inicio'
  | 'pdv'
  | 'catalogo'
  | 'financeiro'
  | 'documentos'
  | 'config'
  | 'sair'
  | 'trocar'
  | 'olho'
  | 'olho-fechado';

const CAMINHOS: Record<NomeIcone, string> = {
  inicio: 'M3 10.5 12 3l9 7.5M5.5 9.5V20h13V9.5',
  pdv: 'M4 7h16l-1.3 11.2a2 2 0 0 1-2 1.8H7.3a2 2 0 0 1-2-1.8L4 7Zm4 0V5.5a4 4 0 0 1 8 0V7',
  catalogo: 'M4 6h16M4 12h16M4 18h10',
  financeiro: 'M4 19V9m5 10V5m5 14v-7m5 7V8',
  documentos: 'M6 3h8l4 4v14H6V3Zm8 0v4h4M9 13h6M9 17h6',
  config:
    'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm8-3.5a8 8 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a8 8 0 0 0-2-1.2L15 3H9l-.5 2.6a8 8 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a8 8 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a8 8 0 0 0 2 1.2L9 21h6l.5-2.6a8 8 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.07-.4.1-.8.1-1.2Z',
  sair: 'M15 17l5-5-5-5M20 12H9M12 20H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h6',
  trocar: 'M7 10h13l-4-4M17 14H4l4 4',
  olho: 'M1 12S5 4 12 4s11 8 11 8-4 8-11 8-11-8-11-8z M9 12a3 3 0 1 0 6 0a3 3 0 1 0 -6 0',
  'olho-fechado':
    'M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24M1 1l22 22',
};

export function Icone({
  nome,
  tamanho = 18,
  className,
}: {
  nome: NomeIcone;
  tamanho?: number;
  className?: string;
}) {
  return (
    <svg
      className={className}
      width={tamanho}
      height={tamanho}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={CAMINHOS[nome]} />
    </svg>
  );
}
