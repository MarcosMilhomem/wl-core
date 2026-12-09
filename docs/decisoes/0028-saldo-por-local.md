# 0028 — Saldo por local sem tirar o total do Produto

Data: 2026-12-09 · Módulo `locais` · Status: aceita

## Contexto
O primeiro cliente de estoque (loja de tecidos) guarda rolos num depósito e expõe peças
na loja; depois vai ter uma filial que só vende. "Quanto tenho" deixou de ter uma
resposta só: é quanto tenho *onde*. Ao mesmo tempo, PDV, catálogo e alerta de mínimo
já leem `Produto.estoqueAtual`, e trocar isso por uma soma em toda leitura quebraria
quem não usa locais.

## Decisão
- `LocalEstoque` (depósito, loja, filial) e `SaldoLocal` (produto × local, com
  `ondeFica`) num módulo desligável, `locais`.
- `Produto.estoqueAtual` continua sendo o total da empresa. Entrada e ajuste num local
  mudam o local **e** o total na mesma transação; transferência muda dois locais e não
  mexe no total.
- Todo movimento grava `localId`. `saldoApos` continua significando o total, como no
  catálogo, para o extrato antigo não mudar de sentido.
- Motivo de entrada e ajuste é lista fechada (sem nota, devolução, correção, outro com
  detalhe obrigatório): relatório por motivo não funciona com texto livre.
- `unidade` do local é só rótulo ("rolo", "peça"); não existe conversão entre locais.
  Um rolo que desce vira uma peça na loja.

## Consequência conhecida
A venda do PDV ainda baixa só o total. Enquanto a empresa com `locais` não vender pelo
PDV (o piloto não vende), soma dos locais = total. Quando a filial de venda entrar, a
venda passa a nascer presa a um local e baixa os dois — trabalho da fase 2.
