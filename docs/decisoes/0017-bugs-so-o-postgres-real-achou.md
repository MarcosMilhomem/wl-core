# 0017 — Quatro bugs que só apareceram com Postgres de verdade

Data: 2026-09-13 · Todas as fases · Status: registrado

## Contexto
Da Fase 0 até aqui, a suíte inteira rodou contra `FakePrisma` (dicionário em memória) e
os testes marcados `integracao` ficaram pulando por falta de um Postgres local. No dia
em que o banco finalmente subiu, 13 dos ~210 testes de integração quebraram na primeira
tentativa. Nenhum era falha do banco — eram quatro bugs reais, dois deles latentes desde
a Fase 0/3, que o fake nunca poderia ter revelado porque ele não reproduz a semântica
exata do Postgres nem do query engine do Prisma.

Isto não é uma crítica ao `FakePrisma` — ele cumpriu o que prometia (isolamento de
tenant, rollback de transação, idempotência de recorrência). É a confirmação exata da
ressalva que os ADRs anteriores já registravam: "pular não é passar".

## Os quatro bugs

**1. `Prisma(auto_register=True)` só pode existir uma vez por processo.**
A biblioteca documenta isso explicitamente (`_registry.py`), mas nem o app
(`app/core/db.py`) nem a fixture de teste (`tests/conftest.py`) precisavam do registro
global — cada um já tinha o próprio `get_prisma()`/`set_prisma()`. `auto_register=True`
era vestigial e quebrava a partir do segundo teste de integração no mesmo processo
pytest. Corrigido trocando por `Prisma()` simples nos dois lugares.

**2. Campo `Json` não aceita `dict` puro no `create()`/`update()`.**
`prisma-client-py` exige o wrapper `from prisma import Json`; um dict comum é ambíguo
com um input de relação aninhada e o query engine recusa com uma mensagem que não
menciona claramente o campo Json como causa raiz. Afetava `LogPlataforma.detalhe`
(Fase 5) e `Documento.conteudo` (Fase 3) — dois campos, quatro pontos de escrita.
`FakePrisma` foi ajustado para desembrulhar `Json(...)` na escrita, mantendo os
testes unitários lendo dict puro (fiel ao que o Postgres real devolve na leitura).

**3. Filtro de período do financeiro excluía o próprio dia.**
`listar_lancamentos` e `resumo` filtravam `data <= meia-noite de "fim"`. Um lançamento
manual nasce à meia-noite (`_dt()`); um lançamento de venda nasce na hora real da venda
(`agora()`, ADR 0006). Qualquer venda feita depois da meia-noite do próprio dia — ou
seja, praticamente toda venda, todo dia — ficava fora do resumo do mês corrente. O
teste unitário correspondente (`test_financeiro.py`) nunca pegou isso porque usa datas
fixas no passado com lançamentos manuais, sempre à meia-noite. Corrigido trocando o
limite superior para `< meia-noite do dia seguinte`.

**4. Hash da assinatura comparava precisões diferentes de tempo.**
`Documento.assinadoEm` é `DateTime` sem `@db.Timestamp`, que o Prisma mapeia por padrão
para `timestamp(3)` no Postgres — milissegundos. `agora()` devolve microssegundos. O
hash era calculado sobre o valor em memória (6 casas) e comparado, na verificação,
contra o valor relido do banco (3 casas, arredondado). Resultado: a verificação
falhava **sempre**, mesmo no documento recém-assinado, sem nenhuma adulteração — o
oposto exato do que a assinatura deveria provar. `FakePrisma` nunca teria pego isso:
ele guarda o objeto Python como está, sem truncar precisão. Corrigido com
`assinatura.precisao_de_persistencia()`, que arredonda para o milissegundo mais
próximo (replicando o arredondamento do Postgres, não truncamento) antes de calcular e
gravar o hash.

## Consequência
- `docs/decisoes` ganha um padrão: bugs de integração encontrados após rodar contra
  banco real merecem registro próprio, porque revelam limites do `FakePrisma` que
  interessam a quem escrever o próximo teste unitário achando que ele é suficiente.
- O bug 3 é o mais sério dos quatro: é um erro de produto que teria acontecido em
  produção desde o primeiro dia, silenciosamente, toda vez que alguém consultasse "hoje"
  ou "este mês" no financeiro.
- O bug 4 derruba a garantia central da Fase 3 (ADR 0009) até ser corrigido: uma
  assinatura que nunca verifica como válida é pior que não ter assinatura, porque
  parece quebrada em vez de parecer ausente.
- 210 testes de integração passam agora, em duas rodadas seguidas sem flakiness.
