# 0019 — Formatação de dinheiro e quantidade nos campos de entrada

Data: 2026-09-13 · Fase 4 (buraco fechado) · Status: aceita

## Contexto
As telas de exibição (tabelas, indicadores) sempre passaram por `lib/formato.ts`
(`brl()`, `quantidade()`). Os **campos de entrada** — Preço em `NovoItem.tsx`,
Mensalidade no onboarding do fornecedor, o valor de cada forma de pagamento na venda —
não passavam por formatação nenhuma: o texto digitado ia direto para o payload da API.

Isso não era só falta de polimento. `ProdutoIn.preco`, `ServicoIn.preco` e
`Assinatura.mensalidade` são `Decimal` no Pydantic, e `Decimal("12,34")` — o que
qualquer pessoa digitaria em português — levanta `ValueError` em Python. Um preço
digitado com vírgula quebraria a validação do backend com 422, sem nenhuma pista na
tela de qual campo era o culpado.

## Decisão
`lib/numero.ts` isola a conversão, reaproveitando `paraCentavos`/`deCentavos` de
`lib/carrinho.ts` (já testados na venda) em vez de reimplementar parsing de dinheiro
uma terceira vez:

- **Dinheiro** — o campo reformata ao perder o foco (`onBlur`), não a cada tecla: mexer
  no texto enquanto a pessoa ainda digita empurra o cursor. Exceção deliberada: o valor
  de pagamento na venda (`Pagamentos.tsx`) já era um campo totalmente controlado,
  recalculado a cada tecla desde a Fase 1 — ali a máscara é ao vivo
  (`centavosParaTextoBr`), e o parser correspondente (`paraCentavosBr`) sabe ignorar o
  próprio ponto de milhar que ele mesmo desenhou no passo anterior.
- **Quantidade** (estoque, duração) — mesma lógica de reformatar ao sair, usando
  `lib/formato.ts::quantidade()` para manter a mesma convenção das tabelas (inteiro sem
  separador de milhar, fracionado com vírgula).
- **Inteiro pequeno** (dia de vencimento, duração em minutos) — sem máscara, só filtro:
  `filtrarInteiro()` recusa qualquer caractere que não seja dígito, tecla a tecla.
- A conversão para o formato que a API espera (`moedaParaApi`, `quantidadeParaApi`) só
  acontece na hora de montar o payload — a tela nunca mostra ao usuário um formato que
  não é o dele.

`components/base.tsx::Campo` ganhou um `aoSair?` opcional (onBlur) para isto, sem
quebrar nenhum dos usos existentes — parâmetro novo, comportamento antigo preservado
quando omitido.

## O bug que apareceu no caminho
`paraCentavos()` (carrinho.ts) espera um decimal simples ("12,34"), não um valor já
mascarado com ponto de milhar ("1.234,56") — que é exatamente o que
`formatarMoedaAoSair` grava de volta no campo. Sem normalizar antes de reparsear,
reabrir um valor já formatado cortaria os centavos: "1.234,56" seria lido como
inteiro "1234" e decimal "56", perdendo o "234" do meio. `paraCentavosBr()` resolve
removendo os pontos de milhar antes de delegar ao parser, sempre que há vírgula no
texto (a vírgula é o que confirma que os pontos são milhar, não decimal). O mesmo
problema, e a mesma correção, se aplicam a quantidades fracionadas grandes.

## Consequência
- 13 testes novos em `lib/numero.ts`, incluindo o round-trip completo (digitar → sair
  do campo → reformata → enviar) tanto para dinheiro quanto para quantidade — é
  exatamente esse caminho que escondia o bug do ponto de milhar.
- `lib/novoItem.ts::montarPayloadNovoItem` passou a converter preço e estoque antes de
  montar o payload; dois testes novos provam que vírgula digitada não quebra mais.
- Áreas que ainda faltam este tratamento porque não têm formulário nenhum ainda
  (ADR 0018): lançamento financeiro manual, emissão de documento pela tela.
