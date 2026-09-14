# 0024 — Item do carrinho vira duas linhas

Data: 2026-09-13 · Fase 1 (correção visual) · Status: aceita

## Contexto
Numa tela de 375px, a linha do item do carrinho cabia nome + estepper (dois botões de
34px + número) + total da linha + botão de remover, todos numa fileira só. Fazendo a
conta do que sobrava para o nome: **menos de 50px**. "Espetinho de carne" saía como
"Espet…"; "Cerveja long neck" como "Cerve…". Em uma tela de PDV, não conseguir ler o
que está sendo vendido é o tipo de "cru" que o usuário reportou.

## Decisão
O item do carrinho passou de uma linha para duas:
- **Linha de cima**: nome (largura livre, quebra em vez de truncar se precisar) + botão
  de remover.
- **Linha de baixo**: preço unitário, estepper de quantidade, total da linha.

O catálogo (`.linha-catalogo`, a lista de baixo, com só nome + preço) não mudou — ali
sempre sobrou espaço de sobra.

## Consequências
- Nome do item sempre legível por inteiro, em qualquer largura de tela.
- Uma linha extra de altura por item do carrinho — troca aceitável: a lista de itens
  raramente passa de 4-5 linhas numa venda de balcão.
