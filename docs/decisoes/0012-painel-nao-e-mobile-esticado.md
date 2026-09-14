# 0012 — O painel web não é o app mobile esticado

Data: 2026-09-12 · Fase 4 · Status: aceita

## Contexto
O design system descrevia só a anatomia mobile (390×844, quatro faixas, tab bar) e
dizia explicitamente que o painel web entraria nele antes de entrar nos componentes.

## Decisão
Tokens e anatomia do painel foram escritos em `docs/design-system.md` **antes** de
qualquer componente, conforme a regra da casa. O painel usa duas colunas — lateral fixa
de 240px e área de conteúdo rolável — em vez das quatro faixas do mobile.

O que muda entre as duas anatomias é **estrutura** e **densidade**. Paleta, tipografia,
raios, regra de moeda e alvo de toque de 44px continuam idênticos.

## Por que não a faixa colorida do mobile
No mobile, o header `--brand-accent` é o que identifica a empresa na tela. No painel a
marca vive na lateral, permanente. Repetir a faixa no topo de cada página brigaria com
ela e cansaria em tela grande. Cabeçalho de página no painel é texto sobre `--bg`.

## `--brand-accent-soft` ganhou seu lugar
Ele existia no `tokens.css` desde a Fase 0 sem uso claro. No painel ele é o fundo do
item de navegação ativo — e só isso. Usar o accent cheio ali transformaria a lateral
num bloco de cor.

## Abaixo de 900px
A lateral vira barra inferior com só os ícones, idêntica à tab bar do mobile. É o mesmo
componente e a mesma lista de itens: não existe navegação "de celular" separada.
