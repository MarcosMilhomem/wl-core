# 0008 — Idempotência da recorrência é garantida pelo banco

Data: 2026-09-12 · Fase 2 · Status: aceita

## Contexto
O job de recorrência vai rodar por cron. Cron duplica execução: retry, dois nós, o
operador rodando à mão depois do job automático. Duplicar o aluguel de fevereiro é o
tipo de erro que o cliente descobre no extrato, não no log.

## Decisão
Três camadas, da mais forte para a mais fraca:
1. `@@unique([tenantId, recorrenciaOrigemId, data])` — o banco recusa a duplicata,
   inclusive entre dois processos simultâneos.
2. `proximaOcorrencia` avança depois de gerar, então a segunda execução nem tenta.
3. O serviço confere a existência antes de criar.

A coluna `recorrenciaOrigemId` é anulável e, em Postgres, NULLs não colidem — então
lançamentos avulsos na mesma data continuam convivendo, que é o comportamento desejado.

## Consequência
- Rodar o job duas vezes no mesmo dia gera zero ocorrências.
- Um job parado por meses recupera todos os períodos de uma vez, sem buracos e sem
  duplicatas.
- A camada 1 é a única que vale sob concorrência real; as outras duas são conveniência.
  Por isso a constraint é testada diretamente contra o Postgres, e não só pelo serviço.

## Relógio
O domínio nunca lê `datetime.now()`: pergunta a `app/core/relogio.py`. Sem isso, o
critério de pronto da fase ("o aluguel aparece sozinho no mês seguinte") só poderia ser
verificado esperando o mês virar.
