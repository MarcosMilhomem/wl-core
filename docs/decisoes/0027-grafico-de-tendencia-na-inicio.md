# 0027 — Gráfico de tendência na Início, em linha e com métrica seletiva

Data: 2026-09-13 · A pedido do usuário · Status: aceita

## Contexto
O usuário pediu um gráfico na Início pra receita, despesa, saldo "e mais métricas",
com escolha do que fica visível, e preferência explícita por linha em vez de barra
— "acho que um gráfico de linha passa mais profissionalismo que um em barra que
parece mais informal".

O único gráfico que já existia (`GraficoCategorias`) é de barras horizontais e
responde outra pergunta: comparação entre categorias num período fechado, não
evolução no tempo. `GET /financeiro/resumo` também só dá totais agregados do
período — nenhum endpoint devolvia uma série diária.

## Decisão
**Sem endpoint novo.** `GET /financeiro/lancamentos` já devolve cada lançamento com
data; `web/lib/serieFinanceira.ts` agrega isso em um ponto por dia no cliente
(`calcularSerie`), incluindo os dias sem lançamento — pra linha não pular de um ponto
a outro como se o dia não tivesse existido.

**Quatro métricas, todas na mesma escala (R$), nenhuma inventada:**
- Receita e Despesa (diárias) — o dado nasce datado, direto do lançamento.
- Saldo do dia (receita − despesa do dia) e Saldo acumulado (soma corrida desde o
  início do período) — dois jeitos de olhar o mesmo resultado, ambos deriváveis sem
  suposição.

O usuário pediu "mais métricas". A tentação óbvia seria plotar "a receber"/"a pagar"
ao longo do tempo — mas `LancamentoFinanceiro.pago` é um booleano de **agora**, sem
`pagoEm`: não há como saber se algo já estava quitado num dia do passado. Uma linha
"a receber histórico" seria inventar dado que o schema não sustenta. Por isso a quarta
métrica é `saldoDia`, e não uma reconstrução de estado passado.

**Cada métrica liga por um chip com ponto de cor, não por legenda estática** —
`GraficoLinha.tsx`, estado local (`useState<Set<Metrica>>`). Ligadas por padrão:
Receita, Despesa, Saldo acumulado. `Saldo do dia` começa desligada — mistura demais
com as outras duas até alguém pedir especificamente por ela.

**Linha, não barra** — documentado agora em `docs/design-system.md` > "Gráfico de
linha": traço 2 (2.5 pro saldo acumulado, que é a linha principal), sem preenchimento
sob a curva (preenchimento sugere volume/comparação, não evolução), no máximo 6
marcações no eixo X (um ponto por dia em 30 dias é ilegível), eixo Y sempre incluindo
o zero.

**A cor do "Saldo acumulado" não é `--brand-accent`.** Foi a primeira tentativa, e o
próprio dado de demonstração revelou o problema: a marca da empresa de teste é
`#b4372c` — o mesmo hex de `--danger`. Numa arquitetura white-label a cor da marca é
arbitrária por definição; qualquer cliente de marca avermelhada teria "Despesa" e
"Saldo acumulado" visualmente idênticos. Corrigido para `--text-strong` — neutro,
sempre contrasta com verde e vermelho, em qualquer marca.

**Tooltip nativo, sem biblioteca.** Cada ponto é um `<circle>` com um `<title>` dentro
— o navegador mostra o valor ao passar o mouse, sem JS extra, seguindo a mesma linha
de "nunca fonte de ícone, nunca dependência externa" que o resto do design system já
segue para ícones.

## Consequências
- `web/lib/serieFinanceira.ts`: 4 funções puras (`calcularSerie`, `diasDoPeriodo`,
  `escalaY`, `indicesDeTicks`), 16 testes, nenhuma precisa montar componente.
- SVG inline, sem dependência nova — mesma convenção dos ícones (`Icone.tsx`).
- Responsivo sem CSS condicional: `viewBox` + `width:100%` deixa o SVG escalar; os
  chips quebram linha em telas estreitas pela mesma classe `.chips` que o resto do
  sistema usa.


## Adendo — curva suave, não reta (mesmo dia, feedback do usuário)
A primeira versão ligava os pontos com reta (`M L L L`). O usuário pediu algo "mais
fluído" — "uma linha que se dobra nas curvas" em vez de "mt retão". `web/lib/curvaSvg.ts`
troca isso por Catmull-Rom convertido pra Bézier cúbica: a curva passa pelos MESMOS
valores exatos (não suaviza o dado, só a forma como o traço liga um dia ao outro).
6 testes cobrindo o caminho gerado — inclusive que o último ponto da curva bate exato
com o último dado, e que zero/um/dois pontos não quebram (sem tangente pra calcular).

Os chips de métrica ganharam transição suave de cor/borda e um leve encolhimento ao
clicar (`transform: scale(0.96)` no `:active`) — o pedido também cobria "nem os
filtros... tá mt bonito".


## Segundo adendo — dois painéis (fluxo em barra + saldo em linha), a partir de referências visuais
O usuário mandou três referências (dashboards com área em degradê sob a linha, brilho
sutil, e um terceiro combinando barra com linha sobreposta) e pediu uma abstração das
três, não uma cópia de nenhuma — "acho que dá pra fazer uma abstração dos 3 modelos
enviados e criar algo bem melhor do que está agora".

A resposta não foi só trocar cor e adicionar brilho. As quatro métricas numa linha só
misturavam dois tipos de grandeza diferentes na mesma escala: receita/despesa são
valor **por dia** (fluxo), saldo acumulado é **soma corrida** (estoque). Quando o saldo
do mês é muito maior que qualquer lançamento diário isolado (o caso comum), forçar as
duas coisas numa escala só espreme o fluxo diário num risco fino perto do zero — e foi
exatamente essa mistura de escalas, com dado esparso (a maioria dos dias zerados), que
produziu o overshoot do primeiro adendo.

Redesenhado como **dois painéis empilhados, mesmo eixo X, escalas Y independentes**:
- **Fluxo (embaixo)** — barra divergente por dia: receita sobe do zero, despesa desce,
  preenchimento em degradê vertical. Bate com a terceira referência (barra + linha) e
  resolve o problema de raiz — um dia isolado de venda não precisa mais de curva
  nenhuma pra ficar bonito, é só uma barra.
- **Saldo (em cima)** — a linha de destaque, com área em degradê até o zero e um
  brilho sutil (`feDropShadow`) — o elemento mais visível nas três referências e o que
  estava totalmente ausente antes (só traço, sem preenchimento).

`web/lib/curvaSvg.ts` ganhou `areaSuave` (fecha a curva monotônica até uma linha de
base, pro preenchimento) ao lado de `curvaMonotona`. `docs/design-system.md` >
"Gráfico de tendência" documenta a decisão de dois painéis em vez de eixo secundário:
eixo duplo resolveria a escala mas convida a comparar posições que não são
comparáveis; painéis separados são a opção honesta.


## Terceiro adendo — 4 painéis separados, não 2 (a pedido direto do usuário)
"faz 4 reparados mesmo" — o usuário pediu de volta 4 métricas em painéis
independentes, desfazendo a fusão em 2 painéis do adendo anterior. Mesmo o combo
fluxo+saldo ainda colocava uma métrica ao lado da outra como se desse pra comparar
posição entre elas (a barra de receita ao lado da linha de saldo, competindo por
leitura). Quatro cards separados, em grade (`repeat(auto-fit, minmax(280px, 1fr))`),
cada um só com a própria escala — nada pede comparação de posição com o vizinho.

`GraficoLinha.tsx` virou um componente pequeno (`MiniGrafico`, ~320×130) repetido 4
vezes; sem estado de toggle (não tem mais porque esconder, cada métrica já tem seu
espaço garantido). Receita e Despesa voltaram a subir só do próprio zero (sem
espelhar contra a outra, que já não divide painel). `docs/design-system.md` >
"Gráfico de tendência" documenta a progressão das três tentativas e por que a atual
ganhou: nenhum painel pede pra ser lido contra o vizinho.

## Quarto adendo — lateral fixa
Pedido junto: "o sidebar tem que ser fixo". Causa raiz em `.painel { min-height:
100vh }` — com `min-height` (só um piso, não um teto) o container crescia além da
tela conforme a página ganhava conteúdo (like a Início, hoje com 4 gráficos a mais),
e quem rolava era a **página inteira**, arrastando a lateral junto. Trocado para
`height: 100vh` (trava a altura); `.conteudo` ganhou `height: 100%` pra herdar essa
trava e seu `overflow-y: auto` (que já existia, mas nunca era acionado porque o pai
crescia em vez de estourar) passou a valer de verdade. `.lateral` ganhou
`overflow-y: auto` de segurança — se a lista de módulos algum dia não couber na tela,
rola só ela, sem esconder "Sair" atrás da borda.

Verificado: `window.scrollY` fica em 0 e `.lateral.getBoundingClientRect()` mantém
`top:0` / altura da viewport inteira mesmo depois de rolar `.conteudo` até o fim —
confirma que é `.conteudo`, e só ele, que rola.
