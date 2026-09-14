import type { Metadata } from 'next';
import { EmpresaProvider } from '../lib/theme/EmpresaProvider';
import './tokens.css';
import './globals.css';

export const metadata: Metadata = {
  title: 'Gestão+',
  description: 'Gestão para pequenos negócios: PDV, catálogo, financeiro e documentos.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        {/* A marca é aplicada na raiz em runtime: trocar de empresa reescreve
            três custom properties, sem deploy e sem rebuild. */}
        <EmpresaProvider>{children}</EmpresaProvider>
      </body>
    </html>
  );
}
