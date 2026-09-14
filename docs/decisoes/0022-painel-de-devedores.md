# 0022 — Painel de devedores, sem tabela nova

Data: 2026-09-13 · Fase 5 (buraco fechado) · Status: aceita

## Contexto
A revisão anterior (ADR 0021) apontou o buraco mais visível que sobrava: "a receber"
era um número sem nome. O dado para nomear quem deve já existia desde a Fase 1 — venda
fiada vira `LancamentoFinanceiro` com `pedidoId`, e `Pedido` carrega `clienteId` — só
nunca tinha sido agrupado nessa forma.

## Decisão
`GET /financeiro/devedores` agrupa por cliente os lançamentos de RECEITA não pagos que
têm pedido vinculado. Não entra: despesa em aberto (é "a pagar", não "a receber") nem
lançamento avulso sem pedido (não há a quem cobrar — a tela de lançamentos já sinaliza
"EM ABERTO" para esse caso).

A busca é em três idas simples (lançamentos → pedidos → clientes, cada uma com um
`where: {"id": {"in": [...]}}`) em vez de um `include` aninhado
(`pedido.include.cliente`). Dois motivos: o `FakePrisma` usado nos testes sem banco só
expande relação num nível, e a soma de três buscas planas custa o mesmo round-trip que
um include aninhado custaria — sem exigir que o fake aprenda a aninhar.

Tela nova em `/painel/financeiro/devedores`, alcançada clicando no cartão "A receber"
(que virou link) tanto na Início quanto no Financeiro — não entrou na navegação
principal porque é uma vista de um dado que já mora no Financeiro, não uma seção nova.
Cada cliente expande para as vendas que compõem a dívida, com "Recebi" quitando ali
mesmo — sem o vaivém de achar a linha certa em Financeiro.

## Consequências
- Nenhuma tabela nova, nenhuma migração: é leitura sobre dado que já existia.
- `Indicador` ganhou a prop opcional `href` (vira `<Link>` quando presente) — outros
  indicadores podem reaproveisar o mesmo padrão de "número clicável leva ao detalhe".
