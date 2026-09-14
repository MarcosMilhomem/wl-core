# 0020 — Número usa algarismo tabular, não fonte mono

Data: 2026-09-13 · Fase 4 (revisão) · Status: aceita

## Contexto
O usuário disse que "a fonte número está bem ruim". Medindo no navegador em vez de
opinar, apareceram duas coisas:

1. O `<link>` do Google Fonts em `app/layout.tsx` carrega **IBM Plex Mono nos pesos
   400 e 600**. O token `--text-metric` pedia **peso 700**. O navegador não recusa um
   peso que não existe: ele engorda o traço por conta própria (*faux bold*). Todo número
   grande do painel — o valor de cada cartão de indicador — vinha borrado, e o motivo
   estava a uma linha de distância do token que o causava.
2. `Instrument Sans`, a fonte de interface que já estava carregada, **tem algarismo
   tabular de verdade**. Medido: sem `tabular-nums` o "1" ocupa 15,4px e o "0" ocupa
   27,3px em corpo 40 — os dígitos dançam numa coluna; com `tabular-nums` ligado, os
   dois medem exatamente 24px.

A regra antiga ("todo número monetário usa `--font-mono` com peso 600") existia por um
motivo correto: alinhar coluna de valor. Só que mono resolve o alinhamento cobrando o
resto junto — o desenho de máquina de escrever, largo, que faz um painel de gestão
parecer terminal.

## Decisão
Novo token `--font-num`, apontado para a fonte de interface, aplicado sempre junto de
`font-variant-numeric: tabular-nums` pela regra única em `globals.css` que cobre
`.num`, `.valor`, `.metric`, `.display` e o campo de valor editável.

`--font-mono` continua existindo e fica reservado para **código**: chave de assinatura,
código de barras, id. Ali o desenho de máquina de escrever é a mensagem, não o ruído.

Alinhamento sem custo de requisição: `Instrument Sans` já vinha nos quatro pesos
(400/500/600/700), então nenhum peso pedido é sintetizado e nenhuma família nova entra
no `<link>`.

## Consequências
- Todo número do sistema alinha em coluna e nenhum é falso-negrito.
- Uma família a menos em uso efetivo (Plex Mono só aparece em código agora).
- **Obrigação nova, escrita no design system:** quem trocar `--font-num` confere os
  pesos no `<link>` do `layout.tsx`. Foi exatamente esse descasamento que causou o
  problema, e ele é invisível — não gera erro, só um traço feio.

## Alternativas descartadas
**Carregar o peso 700 da Plex Mono.** Corrigia o borrado e mantinha o resto do
problema: o número continuaria com desenho de terminal.

**Trocar por uma terceira família só para número** (Geist Mono, Roboto Mono). Mais uma
requisição e mais uma voz tipográfica, para resolver algo que a fonte já carregada
resolve com uma propriedade CSS.
