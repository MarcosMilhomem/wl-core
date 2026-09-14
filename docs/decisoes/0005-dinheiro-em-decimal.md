# 0005 — Dinheiro em Decimal, com flag experimental do Prisma

Data: 2026-09-12 · Fase 1 · Status: aceita

## Contexto
Valores monetários e quantidades (kg, litros) precisam de aritmética exata. Float está
fora de questão. O `prisma-client-py` só aceita `Decimal` com
`enable_experimental_decimal = "true"` no generator.

## Decisão
Ligar a flag e usar `Decimal` — `@db.Decimal(12,2)` para dinheiro, `(12,3)` para
quantidade. Totais são arredondados a duas casas com `quantize` no momento do cálculo.

## Alternativa descartada
Guardar centavos como `Int`. Evitaria a flag experimental, mas espalharia conversões
por todo o código e não resolveria a quantidade fracionada (0,350 kg), que precisaria
de outra escala. Duas representações de número no mesmo domínio é pior que uma flag.

## Consequência
- Mais uma dependência de comportamento experimental do `prisma-client-py`, que já é a
  peça mais frágil da stack (ver 0002). Se essa flag quebrar numa atualização, a saída é
  migrar a camada de dados, não reescrever o domínio.
- O somatório dos pagamentos precisa bater com o total ao centavo; a venda é recusada
  se não bater.
