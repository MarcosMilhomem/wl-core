# 0026 — A venda usa a tela toda no desktop

Data: 2026-09-13 · Correção de UX, a pedido do usuário · Status: aceita

## Contexto
ADR 0012 e o comentário original de `venda/layout.tsx` diziam: "numa tela grande, [a
venda] centraliza com a largura de um celular" — uma moldura de 430px flutuando no
meio de um monitor largo, com cinza sobrando dos dois lados.

O usuário perguntou por que a tela ficava assim ao abrir uma venda a partir do
dashboard. A resposta certa não era "é proposital" e parar por aí — era perguntar se o
propósito ainda fazia sentido pro caso de uso dele. A resposta: **não**. Nas palavras
dele: *"se eu to no dashboard e abri a venda, é pq eu estou vendendo numa tela grande e
não num celular (...) pra mim não faz sentido eu abrir uma venda no notebook e virar
uma simulação mobile."*

A moldura de celular fazia sentido pra um caso (o operador vendendo pelo telefone, de
pé, no balcão) e sobrava justamente no outro caso real do produto: alguém vendendo
sentado, do computador. O comportamento anterior tratava os dois casos como se fossem
um só.

## Decisão
Um corte de CSS, sem duplicar lógica:

- **Abaixo de 900px** (`--bp-painel`, o mesmo corte que o painel já usa): tudo
  exatamente como era. Header colorido, item do carrinho empilhado sobre o catálogo,
  botão "Cobrar" ocupando a largura toda.
- **A partir de 900px**: `.tela-mobile` perde o `max-width` e passa a ocupar a tela
  inteira. Catálogo e carrinho — que já eram duas `<section className="card">` irmãs
  dentro da área rolável — viram duas colunas lado a lado via `display:flex` no
  wrapper novo `.venda-colunas` (catálogo cresce, carrinho fixo em 380px). O rodapé de
  total vira uma barra alinhada à direita, botão do tamanho do texto, não mais esticado
  de ponta a ponta.

O carrinho vazio (`Vazio` component) passou a renderizar sempre em vez de sumir quando
`carrinho.length === 0`: numa coluna fixa ao lado do catálogo, aparecer/desaparecer a
cada primeiro item empurraria o catálogo de lugar a cada venda. No mobile ele continua
oculto quando vazio (`.venda-carrinho-vazio { display: none }` só abaixo de 900px) —
lá a moldura não tem espaço de sobra pra um painel vazio.

O botão "Cobrar" tinha `style={{ width: '100%' }}` **inline** em vez de classe CSS —
inline vence qualquer regra, então nenhum corte de tela conseguiria encolhê-lo de volta
pra `auto` no desktop. Virou `.mob-rodape .botao { width: 100% }`, com a única exceção
(`width: auto`) dentro do `@media (min-width: 900px)`.

Scanner e folha de Pagamento (`.overlay`) não precisaram de ajuste: sem `max-width` na
moldura acima de 900px, eles automaticamente passam a centralizar na tela inteira — o
mesmo padrão que `NovoItem`, `EmitirDocumento` e as outras folhas do painel já usam.

## Consequências
- Verificado nos dois lados do corte: 375px idêntico a antes (screenshot comparado
  antes/depois), 1280px com catálogo grande à esquerda, carrinho fixo à direita, total
  e "Cobrar" alinhados à direita numa barra compacta.
- Nenhuma duplicação de lógica ou de estado: é a mesma árvore de componentes,
  reorganizada só por CSS.
