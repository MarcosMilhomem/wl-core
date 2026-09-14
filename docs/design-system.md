---
status: ativo
tipo: referência
data: 2026-09-12
tags: [gestao-plus, design-system, white-label, claude-code, tokens]
---

# Gestão+ — Sistema de design

Referência de implementação. Vive em `docs/design-system.md` e é citada pelo `CLAUDE.md`.
Valores medidos a partir do protótipo — use exatamente estes, sem arredondar para grade de 4/8px.

Relacionado: [[🚀 Gestão+ — Plano de Desenvolvimento]]

---

## A regra que governa tudo

Existem duas categorias de valor neste sistema, e confundi-las quebra o white label:

**Fixo** — neutros, semânticos, tipografia, espaçamento, raios, alturas. Iguais em todos os clientes, versionados em `tokens.css`. Um componente nunca escreve um hex direto: lê o token.

**Marca** — `--brand-accent`, `--brand-accent-soft`, `--brand-on-accent`, mais logo e nome de exibição. São os **únicos** quatro valores que mudam por empresa, vêm de `EmpresaConfig` e são injetados como CSS custom properties na raiz em runtime.

Corolário que vale repetir: **cores semânticas nunca herdam a marca.** Sucesso é verde em todo cliente, erro é vermelho em todo cliente. Se o accent da empresa for verde, sucesso continua sendo `--success` — não vira "a cor da marca".

---

## Injeção do tema

```ts
// web/lib/theme/applyBrand.ts
type Brand = {
  accent: string;
  accentSoft: string;
  onAccent: string;
};

export function applyBrand(brand: Brand, root: HTMLElement = document.documentElement) {
  root.style.setProperty('--brand-accent', brand.accent);
  root.style.setProperty('--brand-accent-soft', brand.accentSoft);
  root.style.setProperty('--brand-on-accent', brand.onAccent);
}
```

Chamado quando a empresa ativa muda — na carga inicial e na troca de empresa. Nenhum deploy, nenhum rebuild: é uma linha de banco virando três custom properties.

---

## Tipografia

Duas famílias, carregadas do Google Fonts. `Instrument Sans` para interface **e para
número**; `IBM Plex Mono` só para código — chave de assinatura, código de barras, id.

| Papel | Tamanho / peso | Uso |
|---|---|---|
| display | 34 / 700, tracking -0.02em | valor principal de uma tela (saldo, total do dia) |
| title | 20 / 700, tracking -0.01em | título de tela |
| subtitle | 15 / 600 | nome da empresa, título de bloco |
| body | 13 / 500 | conteúdo de lista, nome de item |
| caption | 11 / 400 | detalhe secundário, data, categoria |
| label | 10 / 600, tracking 0.06em, caixa alta | rótulo de seção |

### Número

Todo número — dinheiro, quantidade, contagem — usa `--font-num`, que é a fonte de
interface com **algarismo tabular** ligado (`font-variant-numeric: tabular-nums`). Não é
mono. A classe `.num` (ou o mixin de `globals.css`) é o único jeito de aplicar.

O que se quer de número em tela é uma coisa só: que a coluna alinhe e que o olho compare
`1.240,00` com `998,00` sem recontar dígito. Tabular entrega isso — em Instrument Sans
todo algarismo mede exatamente 24px em corpo 40, medido no navegador. Mono também
entregava, mas cobrava o resto junto: o desenho de máquina de escrever, largo demais,
que faz um painel de gestão parecer terminal.

Peso: **600** em valor de linha e de tabela, **700** em métrica grande. Nunca peça um
peso que a fonte não carrega — o navegador não recusa, ele engorda o traço na força
bruta e o número sai borrado. Quem muda `--font-num` é responsável por conferir os pesos
no `<link>` do `layout.tsx`.

Formato BRL sempre com separador de milhar: `R$ 1.240,00`, nunca `R$ 1240,00`.
Quantidade inteira sai sem separador (`1200`, não `1.200`) — é contagem de peça, não
dinheiro.

---

## Anatomia de tela (mobile, 390×844)

Quatro faixas, nesta ordem, sem exceção:

1. **Header** — `flex-shrink: 0`. Fundo `--brand-accent` quando a tela pertence à empresa (Início, PDV); fundo `--surface` com `border-bottom` quando é uma tela de trabalho (Financeiro, Documento). Padding `22px 20px 18px`.
2. **Área rolável** — `flex-grow: 1`, `overflow-y: auto`, barra de rolagem oculta. Padding `16px 20px 12px`, `display: flex; flex-direction: column; gap: 14px`.
3. **Rodapé de ação** — opcional, `flex-shrink: 0`. Fundo `--surface`, `border-top: 1px solid --border`, padding `14px 20px`. É onde vive o botão primário da tela.
4. **Tab bar** — `flex-shrink: 0`, sempre a última. Fundo `--surface`, `border-top: 1px solid --divider`, padding `10px 20px 12px`. Quatro itens de 62px, ícone 18×18 raio 5, rótulo 9/600. Item ativo usa `--brand-accent`; inativos usam `--text-disabled`.

**Sem chrome falso.** Não desenhe barra de status do sistema nem teclado virtual — no aparelho real eles renderizam por cima e o desenho fica duplicado.

---

## Componentes

### Botão

Altura 50, raio 11, texto 15/600, centralizado.

| Variante | Fundo | Texto | Borda |
|---|---|---|---|
| primário | `--brand-accent` | `--brand-on-accent` | — |
| secundário | `--surface` | `--text` | 1px `--border` |
| confirmar | `--success` | `#ffffff` | — |
| desabilitado | `--divider` | `--text-disabled` | — |

O botão primário de uma tela é único e vive no rodapé de ação.

### Chip

Altura 44, raio pill, padding lateral 15, texto 12/600, `gap: 7px` com o ponto de cor (8×8, raio pill) quando houver.

- selecionado: fundo `--text-strong`, texto `#ffffff`, borda `--text-strong`
- normal: fundo `--surface`, texto `--text`, borda 1px `--border`
- criar novo: fundo `--surface`, borda 1px **tracejada** `--text-disabled`, texto `--text-muted`

### Badge

Texto 9/600, raio 4, padding `4px 7px`. Quando o conteúdo do badge for um
código (chave de assinatura), aí sim `--font-mono` — é código, não palavra.

| Estado | Texto | Fundo |
|---|---|---|
| recorrente | `--warning-ink` | `--warning-soft` |
| pago | `--success` | `--success-soft` |
| vencido | `--danger` | `--danger-soft` |

### Campo

Altura 44, raio 10, fundo `--surface`, borda 1px `--border`, padding lateral 14, `gap: 10px`. Ícone 15×15 em `--text-faint`, placeholder 14px em `--text-faint`.

Dentro de um header colorido, o campo inverte: fundo `rgba(255,255,255,0.16)`, sem borda, texto e ícone em branco a 85%.

### Interruptor

46×27, raio pill, padding 3. Botão interno 21×21 branco, raio pill. Ligado: fundo `--success`, `justify-content: flex-end`. Desligado: fundo `--border-strong`, `flex-start`.

### Card

Fundo `--surface`, borda 1px `--border`, raio 12, padding `15px 16px`. Não empilhe sombra com borda — o sistema usa borda, não elevação.

### Linha de lista

Padding vertical 12, `gap: 12px`, `border-bottom: 1px solid --divider`. A última linha do card não leva borda. Valores monetários alinham à direita em `--font-num` 13/600 tabular, coloridos por `--success` (entrada) ou `--danger` (saída).

### Sheet (folha inferior)

Raio `18px 18px 0 0`, padding `18px 20px 26px`, alça 38×4 em `--border-strong` centralizada. Fundo do overlay `rgba(22,24,29,0.45)`.

### Marca da empresa

Quadrado 32×32 raio 9 em contexto de documento; círculo 32×32 em contexto de navegação. Fundo `rgba(255,255,255,0.24)` sobre header colorido, ou `--brand-accent` sobre fundo claro. Iniciais em 12/700.

---

## Ícones

Sempre SVG inline, traço de 2 a 2.4, grade de 24, `stroke-linecap="round"`. Nunca emoji, nunca fonte de ícone. Tamanhos em uso: 12 (dentro de chip), 15 (campo), 16–18 (header e ação), 18 (tab bar).

---

## Acessibilidade e toque

Nenhum elemento clicável abaixo de 44px de altura — inclui chips, botões de remover item e itens de lista acionáveis. Quando o visual pedir algo menor, mantenha a área de toque em 44 e reduza só o desenho interno.


---

## Painel web (Fase 4)

O painel não é o app mobile esticado. O mobile é de uso em pé, com uma mão, no balcão;
o painel é de uso sentado, para ler números e mexer em cadastro. O que muda é a
**estrutura** e a **densidade** — nunca a paleta, a tipografia ou os raios.

### Estrutura

Duas colunas, não quatro faixas:

1. **Barra lateral** — `--w-sidebar` (240px), `flex-shrink: 0`, fundo `--surface`,
   `border-right: 1px solid --border`. Contém a marca da empresa no topo, a navegação,
   e o seletor de empresa no rodapé. Abaixo de `--bp-painel` (900px) ela vira uma barra
   inferior idêntica à tab bar do mobile.
2. **Área de conteúdo** — `flex-grow: 1`, `overflow-y: auto`, fundo `--bg`. Dentro dela,
   um container de `--w-conteudo` (1120px) centralizado com padding `--space-7`.

Cabeçalho de página é texto sobre `--bg`, sem faixa colorida: no painel, a marca vive na
lateral. Faixa `--brand-accent` no topo de cada página brigaria com a lateral e cansaria
em tela grande.

### Densidade

O painel usa a mesma escala tipográfica, com dois acréscimos para tabela e números:

| Papel | Tamanho / peso | Uso |
|---|---|---|
| metric | 26 / 700, tracking -0.02em, tabular | número de um cartão de indicador |
| cell | 12 / 500 | célula de tabela |

Altura de linha de tabela: `--h-linha` (44px), mantendo o alvo de toque. Cabeçalho de
tabela usa o papel `label` já definido.

### Componentes novos

**Cartão de indicador** — `--radius-card`, borda `--border`, padding `--space-5`.
Rótulo em `label`, valor em `metric` (tabular, não mono), variação em `caption`. Variação positiva usa
`--success`, negativa usa `--danger` — nunca a cor da marca, pela regra de sempre.

**Tabela** — `width: 100%`, `border-collapse: collapse`. Cabeçalho com
`border-bottom: 1px solid --border`; linhas com `--divider`; última linha sem borda.
Coluna de valor alinha à direita em `--font-num` 12/600 tabular. Linha inteira clicável mantém 44px.

**Item de navegação** — altura 40, raio `--radius-control`, padding lateral `--space-3`,
`gap: --space-3`, ícone 18×18. Ativo: fundo `--brand-accent-soft`, texto
`--brand-accent`, peso 600. Inativo: texto `--text-muted`, fundo transparente; no hover,
fundo `--divider`.

Este é o **único** lugar onde `--brand-accent-soft` aparece como fundo de área — ele
existe para isto. Usar o accent cheio no item ativo tornaria a lateral um bloco de cor.

**Gráfico por categoria** — barras horizontais, altura 8, raio `--radius-pill`. A cor de
cada barra vem da categoria (`Categoria.cor`), definida pelo cliente no cadastro. Não é
cor de marca nem cor semântica: é dado. O gráfico nunca inventa paleta.

**Gráfico de tendência** — quatro painéis separados, um por métrica, em grade
2 colunas (`repeat(auto-fit, minmax(320px, 1fr))`), mesmo eixo X (os dias do período)
em todos. Não é só gosto por simetria: receita e despesa são valor **por dia** (fluxo
— sobe e desce sem carregar o dia anterior), saldo acumulado é **soma corrida**
(estoque — carrega tudo desde o início do período), e as duas raramente têm a mesma
ordem de grandeza. Uma tentativa anterior colocou os quatro numa linha só; depois num
combo de dois painéis com eixos independentes. As duas ainda forçavam alguma
comparação de posição entre métricas que não são comparáveis. Quatro painéis
separados — cada um com sua própria escala, sem nenhum pedindo pra ser lido contra o
vizinho — é a versão que não inventa relação nenhuma entre eles.

Cada painel é só a forma que serve a própria métrica:

| Métrica | Cor | Forma |
|---|---|---|
| Receita | `--success` | barra, degradê vertical, sobe do zero |
| Despesa | `--danger` | barra, degradê vertical, sobe do zero |
| Saldo acumulado | `--text-strong` | linha 2.5 + área em degradê + brilho sutil |
| Saldo do dia | `--text-muted` | linha 2, sem área — o painel mais simples dos quatro |

**Barra (Receita, Despesa)** — sobe do zero, raio de canto 3, preenchimento em
degradê vertical (opaco perto do zero, ~15% de opacidade na ponta) — sólido chapado
pareceria bloco de Lego; o degradê é o que lê como dado, não como ícone. Cada uma no
seu próprio painel: não precisam mais dividir direção (pra cima/pra baixo) com a
outra, porque não dividem espaço com a outra.

**Linha (Saldo acumulado, Saldo do dia)** — interpolação monotônica
(Fritsch–Carlson, a mesma técnica do `curveMonotoneX` do D3), nunca Catmull-Rom
simples: uma curva suave que ultrapassa o valor real entre dois pontos (overshoot) é
um bug visual, não só estética — um mês com um único lançamento no meio de dias
zerados faz uma curva ingênua mergulhar abaixo de zero antes e depois do pico, dando
a entender um saldo negativo que nunca existiu. Monotônica garante que a curva nunca
sai do intervalo `[mín, máx]` dos dois pontos que ela liga. Saldo acumulado — a
métrica de destaque — leva também a área em degradê até a linha de zero
(`--text-strong` a ~12% de opacidade no topo, transparente na base) e um brilho sutil
(`feDropShadow`, raio ~2.5, opacidade ~25%); Saldo do dia fica só no traço, sem área
nem brilho — é o painel que alguém abre depois de olhar os outros três, não o
primeiro.

`--brand-accent` nunca entra aqui, mesmo no painel de destaque: é livre por empresa,
e um cliente de marca avermelhada colidiria com `--danger` no painel ao lado.
`--text-strong` é neutro e sempre contrasta, em qualquer marca.

Cada painel leva 2 rótulos no eixo Y (mínimo e máximo, em `--font-num` tabular — o
espaço é menor que um gráfico de painel único, então dois bastam) e no máximo 4
marcações no eixo X — em 30 dias, uma por dia é ruído ilegível. Valor exato de cada
dia mora no tooltip nativo (hover), não no rótulo do eixo.

O gráfico nunca reconstrói histórico que o dado não sustenta: "a receber" e "a pagar"
são estado *de agora* (`pago: boolean`, sem data de quitação) — plotar como se
fossem uma série no tempo seria inventar dado. Por isso a tendência mostra só o que
nasce datado de verdade: receita, despesa e os dois saldos derivados deles.

### Estados vazios

Todo bloco que pode vir vazio mostra uma frase curta em `--text-muted` centralizada com
padding `--space-8`, e — quando houver ação óbvia — um botão secundário. Tabela vazia
nunca mostra só o cabeçalho.

### O que continua valendo

Tudo o que está acima nesta página: paleta, tokens, regra de moeda (`R$ 1.240,00` em
tabular 600), ícones SVG inline, alvo de toque mínimo de 44px, e a regra que governa tudo —
componente lê token, nunca escreve hex.

---

## O que este documento não decide

Tema escuro e densidade para tablet ainda não têm tokens definidos. Quando entrarem,
entram aqui primeiro e nos componentes depois — nunca o contrário.
