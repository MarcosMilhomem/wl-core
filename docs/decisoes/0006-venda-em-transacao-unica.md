# 0006 — A venda é atômica ou não acontece

Data: 2026-09-12 · Fase 1 · Status: aceita

## Contexto
Confirmar uma venda escreve em cinco tabelas: pedido, itens, movimento de estoque,
pagamentos e lançamento financeiro. Uma falha no meio deixaria o pior estado possível —
estoque baixado sem venda registrada, ou venda registrada sem receita.

## Decisão
Tudo dentro de `TenantDB.transacao()`, que abre a transação do Prisma preservando o
tenant lá dentro. A validação de estoque acontece *dentro* da transação: faltar estoque
no terceiro item desfaz a baixa dos dois primeiros.

Cancelar um pedido é o mesmo movimento ao contrário, também em transação: devolve o
estoque (com movimento registrado, não apagando o antigo) e remove o lançamento.

## Consequência
- Nunca existe venda pela metade.
- Saldo de estoque só muda por `ajustar_estoque`, que grava o movimento junto — editar
  o cadastro do produto não mexe no saldo, de propósito.
- A numeração sequencial por empresa usa `max(numero)+1` dentro da transação. Dois
  caixas simultâneos podem colidir na unique `(tenantId, numero)` e um dos requests
  falha. No volume de um pequeno negócio isso é raro e o retry é o operador; se virar
  problema real, troca por sequence dedicada por tenant.
