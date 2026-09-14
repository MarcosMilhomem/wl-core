# 0018 — O painel não tinha nenhum formulário de criação

Data: 2026-09-13 · Fase 4 (buraco fechado) · Status: aceita

## Contexto
Depois que o banco subiu e as cinco fases passaram a rodar contra Postgres real
(ADR 0017), o usuário tentou o fluxo mais básico do produto — cadastrar um produto e
vender — e não conseguiu. Auditoria confirmou: **nenhuma tela do painel tinha
formulário de criação**. `/painel/catalogo` só listava produtos e serviços; não existia
`/painel/clientes`. As APIs (`POST /catalogo/produtos`, `/servicos`, `/clientes`)
estavam prontas e testadas desde a Fase 1 — a interface nunca as chamou.

Isto não apareceu antes porque toda a Fase 4 foi validada por typecheck, build e
`vitest`, nenhum dos quais aciona uma tela e clica em nada. O primeiro uso humano da
interface, depois de cinco fases, encontrou o buraco na primeira tentativa.

## Decisão
Uma folha de cadastro única (`app/painel/catalogo/NovoItem.tsx`) para os três tipos —
produto, serviço, cliente — reaproveitando as classes `.overlay`/`.sheet` já usadas
pelo leitor de código de barras e pela folha de pagamento da venda. `/painel/catalogo`
ganhou uma terceira aba (Clientes) e um botão "Novo" contextual à aba ativa.

A montagem do payload (`lib/novoItem.ts`) fica fora do componente, seguindo o padrão já
estabelecido em `lib/carrinho.ts` e `lib/senha.ts`: um payload que diverge do schema do
backend (`ProdutoIn`, `ServicoIn`, `ClienteIn`) só apareceria depois de preencher tudo e
apertar salvar — aqui é testável sem montar tela.

## Por que só produto/serviço/cliente, e não financeiro/documentos também
O critério era destravar "a base do sistema" citada pelo usuário: cadastrar produto →
vender → ver o financeiro preenchido sozinho pela venda (ADR 0006). Lançamento manual e
emissão de documento pela tela continuam sem formulário — API pronta, interface
pendente — e ficam para quando alguém tentar usá-los e sentir a falta, ou para quando
alguém pedir explicitamente, em vez de eu presumir o próximo buraco.

## Consequência
- 11 testes novos (`lib/novoItem.test.ts`) cobrindo a montagem de payload dos três
  tipos, incluindo os casos que já causaram bug em outras partes do projeto: campo
  opcional vazio virando `null` em vez de string vazia, e interruptor desligado
  zerando os campos associados.
- Lição de processo, não só de código: uma tela sem clique nenhum não prova que o
  fluxo funciona, só que compila. O próximo lugar onde isso importa é
  `/painel/financeiro` (lançamento manual) e `/painel/documentos` (emitir pela tela).
