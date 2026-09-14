# 0021 — A API estava completa; a interface, pela metade

Data: 2026-09-13 · Revisão das cinco fases · Status: aceita

## Contexto
O usuário disse que o sistema parecia "cru, com erro de lógica e incompleto". Em vez de
discutir a impressão, simulei um dia de operação contra a API rodando: cadastrar
cardápio, vender no balcão com pagamento dividido, vender fiado, estourar estoque,
cancelar venda, conferir o caixa, emitir documento, e tentar enxergar o tenant vizinho.

**A lógica de negócio passou em tudo o que importa.** Venda com pagamento a menos: 422.
Vender 50 com 2 em estoque: 409. Fiado sem cliente: 422. Desconto maior que o total:
422. Cancelamento devolveu o estoque *e* removeu a receita do caixa. Outra empresa viu
zero produtos alheios e levou 404 ao pedir um por id. A sensação de "erro de lógica"
não vinha do backend.

Vinha de um desequilíbrio: **a API estava completa e a interface chamava menos da
metade dela**. O levantamento de rotas de escrita sem nenhum caminho pela tela:

| O que a API fazia | O que a tela oferecia |
|---|---|
| `POST /financeiro/lancamentos` | nada — impossível lançar aluguel, luz, fornecedor |
| `PUT /financeiro/lancamentos/{id}/pago` | nada — o fiado nunca fechava |
| `POST /financeiro/categorias` | nada — o gráfico "por categoria" só dizia "sem categoria" |
| `POST /catalogo/produtos/{id}/estoque` | nada — **o estoque só sabia descer** |
| `PUT /catalogo/produtos/{id}` (e serviço, cliente) | nada — mudar preço era apagar e recriar |
| `POST /documentos/de-pedido/{id}` | nada — a tela de documentos só listava |
| `POST /documentos/{id}/assinar` | botão nenhum, e bloqueado (ver abaixo) |

O mais fatal é o do estoque. Cada venda tirava saldo e nada nunca devolvia: em uma
semana de uso real todo produto zera e o PDV passa a recusar venda por "estoque
insuficiente", com o depósito cheio. O sistema se desligaria sozinho.

Houve ainda um buraco fechado por baixo: `Usuario.verificado` nasce `false`, o módulo de
documentos recusa assinar sem ele, e **nenhuma rota do sistema o ligava** — só os
testes, por escrita direta no banco. Assinatura era uma funcionalidade inalcançável em
produção, e o comentário no próprio teste já dizia "o fluxo de verificação é da Fase 5".

## Decisão
Fechar a interface até a superfície da API, sem inventar regra nova no backend:

- **Financeiro** ganhou folha de lançamento manual (com categoria criada ali mesmo, e
  recorrência), quitar/reabrir e excluir. Excluir recusa lançamento que veio de venda:
  apagar só o lado do caixa deixaria a venda sem receita, e o caminho certo é cancelar a
  venda.
- **Catálogo** ganhou edição dos três tipos e folha de ajuste de estoque com motivo
  obrigatório. Na edição, o saldo aparece como texto, não como campo — o backend já
  ignorava `estoqueAtual` no `PUT`, e a tela passou a contar a mesma história.
- **Documentos** ganhou emissão a partir de uma venda e botão de assinar.
- **Verificação de conta** virou `PUT /plataforma/empresas/{id}/verificar`, no painel do
  fornecedor. Fica ali de propósito: a assinatura só vale porque alguém de fora
  confirmou a identidade, e uma conta que se autoverifica não confirma nada.
- **Início** passou a abrir com o dia de hoje e um botão "Nova venda". Antes abria com
  o fechamento do mês e não tinha, em canto nenhum, caminho para registrar uma venda.

## Consequências
- Todo endpoint de escrita do produto tem hoje um caminho pela tela.
- `AcaoPlataforma` ganhou `CONTA_VERIFICADA` e `VERIFICACAO_REVOGADA`; verificar
  identidade é ato administrativo e entra na auditoria com autor e motivo.
- O teste que verificava a conta escrevendo direto no banco deixou de ser a única forma
  de chegar lá.

## A lição, que é a mesma do ADR 0018 e precisa parar de se repetir
Cinco fases fecharam com suíte verde. A suíte cobre a API; ela não abre tela nem clica
em botão. Uma fase não está pronta porque o teste passou — está pronta quando o fluxo
que ela promete foi percorrido por alguém, de ponta a ponta, pela interface. O
levantamento desta ADR levou minutos e podia ter sido feito ao fim de cada fase:
listar as rotas de escrita e perguntar, de cada uma, *qual botão chama isto*.
