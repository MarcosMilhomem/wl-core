# 0015 — Três caminhos para o código chegar na venda

Data: 2026-09-12 · Fase 1 (atrasada) · Status: aceita

## Contexto
O roadmap trata o leitor de código de barras como o ponto de validação técnica do
projeto — *"avaliar nativo só depois de validar a câmera/leitor"*. É a decisão que
define se o mobile pode ser PWA ou precisa ser app nativo.

## Decisão
Três caminhos, escolhidos em runtime, atrás da mesma interface:

1. **`BarcodeDetector`** — API nativa do navegador. Rápida, zero peso de bundle,
   disponível no Chrome/Android, que é o aparelho da maioria dos balcões no Brasil.
2. **ZXing em JavaScript** — mais lento e mais pesado, mas funciona no Safari do iPhone,
   onde o `BarcodeDetector` não existe. Carregado sob demanda (`import()` dinâmico), então
   quem nunca abre o leitor não paga por ele.
3. **Leitor USB de balcão** — se comporta como teclado: digita os dígitos numa rajada e
   termina com Enter. Uma escuta global distingue essa rajada da digitação humana pelo
   intervalo entre teclas (50ms). Não envolve câmera.

E, sempre, digitação manual — caminho de primeira classe na folha do leitor, não um
fallback escondido.

## Por que a digitação manual não é opcional
A câmera exige contexto seguro (HTTPS ou localhost). Um celular acessando o dev server
por IP tem a câmera bloqueada pelo navegador, sem erro óbvio. Em produção com HTTPS isso
some, mas durante o desenvolvimento — e em qualquer aparelho antigo — a digitação é o que
mantém a tela utilizável.

## Conclusão para a decisão do roadmap
**PWA é viável.** Os três caminhos cobrem Android, iPhone e leitor de mesa sem app
nativo. O que falta para fechar essa decisão é o teste em aparelho real com HTTPS — o
código está pronto, a validação de campo não foi feita.

## Consequência
- `+@zxing/browser` e `+@zxing/library` nas dependências, carregados só quando usados.
- Uma leitura repetida do mesmo código é ignorada por 1,5s: a câmera lê o mesmo quadro
  várias vezes por segundo e somaria cinco unidades num aponte só.
- Vibração curta a cada leitura: no balcão, olhar para a tela custa tempo.
