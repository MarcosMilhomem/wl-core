# 0007 — O lançamento recorrente é o molde e a primeira ocorrência

Data: 2026-09-12 · Fase 2 · Status: aceita

## Contexto
Recorrência pede duas coisas: a *regra* ("todo dia 5, R$ 1.500") e as *ocorrências*
(o aluguel de janeiro, o de fevereiro). O desenho óbvio seria um modelo `Recorrencia`
separado gerando lançamentos.

## Decisão
Um modelo só. Um `LancamentoFinanceiro` com `frequencia` preenchida é, ao mesmo tempo,
a primeira ocorrência real e o molde das seguintes. As ocorrências geradas apontam de
volta por `recorrenciaOrigemId` e nunca têm `frequencia` própria — molde de molde
não existe.

O dia do mês original fica em `diaAncora`.

## Consequência
- O aluguel de janeiro é um lançamento de janeiro de verdade: aparece no resumo do mês,
  sem linha fantasma nem registro de configuração vazando para as listagens.
- `proximaOcorrencia = NULL` significa "não gera mais", seja por ter passado de
  `recorrenciaAte`, seja por encerramento manual.
- Ocorrência gerada nasce com `pago = false`: o mês seguinte ainda não foi pago.
- Custo: a listagem de lançamentos mistura moldes e ocorrências. Como o molde é um
  lançamento legítimo, isso é a semântica certa, não um efeito colateral.

## Sobre o dia 31
`diaAncora` existe porque sem ele um aluguel do dia 31 escorregaria para sempre:
31/jan geraria 28/fev, e a partir daí 28/mar, 28/abr. Com a âncora, fevereiro é a
exceção e março volta ao 31.
