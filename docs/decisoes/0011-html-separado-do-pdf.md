# 0011 — HTML e PDF são camadas separadas

Data: 2026-09-12 · Fase 3 · Status: aceita

## Contexto
WeasyPrint depende de bibliotecas de sistema (Pango/Cairo/GDK-PixBuf; no Windows, o
pacote GTK). Num ambiente sem elas, importar WeasyPrint no serviço faria o app inteiro
deixar de subir — inclusive as rotas que não geram PDF.

## Decisão
- `template.py` produz o HTML e é onde a marca entra. Sem dependências de sistema.
- `pdf.py` converte HTML em PDF, com import tardio e erro explicativo dizendo o que
  instalar.
- A rota `/documentos/{id}/html` expõe o mesmo conteúdo, para pré-visualizar e como
  saída em ambientes sem GTK.

## Consequência
- O teste que o plano nomeia ("dois PDFs de empresas diferentes com marcas diferentes")
  roda em qualquer máquina, porque a marca é uma propriedade do HTML.
- A conversão em si só é verificada onde o WeasyPrint carrega; esses testes pulam com
  motivo explícito em vez de passar em silêncio.
- Produção precisa do GTK instalado na imagem. Isso é requisito de deploy, não de
  desenvolvimento.
