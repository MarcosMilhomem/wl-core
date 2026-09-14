# 0004 — O financeiro nasce na Fase 1, não na Fase 2

Data: 2026-09-12 · Fase 1 · Status: aceita

## Contexto
O roadmap põe o financeiro na Fase 2. Mas o critério de pronto da Fase 1 diz que ao
fechar uma venda "o lançamento aparece no financeiro, sem passo manual". Não dá para
cumprir isso sem que `LancamentoFinanceiro` exista.

## Decisão
`Categoria` e `LancamentoFinanceiro` entram no schema já na Fase 1, com o mínimo:
a venda cria um lançamento de receita, e a categoria "Vendas" é criada sob demanda,
uma por empresa.

Fica para a Fase 2 tudo o que é regra de financeiro de verdade: categorias livres
geridas pelo usuário, recorrência com materialização automática, gráficos.

## Consequência
- A Fase 1 fecha de verdade, em vez de fechar com um TODO.
- A Fase 2 começa com o modelo já de pé e gasta o tempo nas regras, não no schema.
- Risco: a Fase 2 pode querer mudar o formato do lançamento. Como as vendas da Fase 1
  já gravam nele, uma migração pode ser necessária. Aceito — o alternativo era a Fase 1
  não cumprir o próprio critério.
