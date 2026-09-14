# 0023 — Overlay preso à moldura, não ao monitor

Data: 2026-09-13 · Fase 1 (correção visual) · Status: aceita

## Contexto
`.tela-mobile` (ADR 0012) centraliza a tela de venda numa coluna de 430px em telas
largas — "numa tela grande, centraliza com a largura de um celular". Mas `.overlay`
(usado pelo Scanner e pela folha de Pagamento) é `position: fixed; inset: 0`, que se
ancora na *janela do navegador*, não em nenhum ancestral do DOM — `position: fixed`
ignora contêineres comuns.

Resultado, visível só em tela larga (o caso comum de operador testando no desktop
antes de embarcar no celular, ou de um balcão com monitor): abrir o leitor de código de
barras ou a folha de pagamento fazia o modal aparecer centralizado no monitor inteiro,
longe da moldura de celular — parecia dois componentes quebrados um do outro.

## Decisão
`.tela-mobile` ganhou `position: relative` e `transform: translateZ(0)`. `transform`
(mesmo um "nulo", `translateZ(0)`) cria um bloco de conteúdo para descendentes com
`position: fixed`, pela definição do próprio CSS — a partir daí, `inset: 0` dentro do
overlay passa a valer contra a moldura de 430px, não contra a janela.

Só `.tela-mobile` mudou. `.overlay`/`.sheet` continuam `position: fixed` puro nos
outros lugares que os usam (catálogo, financeiro, documentos, plataforma) — ali o
contexto é o painel desktop de duas colunas, sem moldura, e cobrir a janela inteira é o
comportamento certo.

## Consequências
- Verificado nos dois tamanhos: em 375px (mobile de verdade) nada mudou — a moldura já
  ocupava a viewport inteira. Em 1280px, o scanner e o pagamento passaram a abrir
  dentro da moldura, no lugar certo.
