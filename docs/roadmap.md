---
status: em andamento
tipo: plano-de-desenvolvimento
data: 2026-09-11
tags: [produto, white-label, gestao-plus, pdv, claude-code, arquitetura, roadmap]
---

# 🚀 Gestão+ — Plano de Desenvolvimento para Claude Code

Plano executável do sistema white label de gestão/PDV. Escrito para ser consumido fase a fase pelo Claude Code: cada fase tem escopo fechado, critério de pronto e um prompt inicial pronto para colar.

Relacionado: [[🚀 Gestão+ — Plano de Desenvolvimento]] · [[Espetaria System]] · [[FinTrack]]

---

## 1. Definição do produto

Sistema de gestão para pequenos negócios (PDV, catálogo, financeiro, documentos), vendido como **white label**: uma base única, personalizada visualmente por cliente (logo, cores, nome) via configuração — nunca via fork de código.

**Modelo comercial fechado:**

- Cliente usa a base como está → apenas mensalidade, setup opcional/simbólico
- Cliente quer funcionalidade fora da base → módulo extra, orçado e cobrado à parte
- Personalização visual (marca) está inclusa na base, não é extra

**Fronteira da base** (tudo fora disto é módulo pago):

| Dentro da base | Fora da base (módulo extra) |
|---|---|
| Catálogo de produtos e serviços | Integração com ERP/sistema de terceiros |
| PDV / venda rápida + leitor de código de barras | Relatórios sob medida |
| Controle de estoque com baixa automática | Fluxos de aprovação customizados |
| Financeiro (categorias livres, recorrência) | Notificações por SMS / canais extras |
| Documentos em PDF (orçamento, recibo, OS) + assinatura | Assinatura ICP-Brasil |
| Multiempresa e multiusuário | Cobrança recorrente por aluno/assinante (vertical Arena) |
| Personalização visual por cliente | App nativo dedicado |

---

## 2. Stack e decisões travadas

- **Backend:** FastAPI + Prisma (Python), PostgreSQL desde o início
- **Frontend:** Next.js (web) — mobile como PWA na v1; avaliar nativo só depois de validar a câmera/leitor de código de barras
- **Multiempresa:** `tenant_id` em toda tabela de negócio, nunca schema separado
- **White label:** tabela `EmpresaConfig` (logo, cor primária, nome de exibição) + `EmpresaModulo` (liga/desliga funcionalidade por empresa)
- **PDFs:** geração server-side (WeasyPrint)
- **Assinatura digital:** hash + carimbo vinculado à conta verificada (não ICP-Brasil na v1)
- **Pagamento da assinatura:** Pix direto (Mercado Pago ou similar), sem depender de loja de app

---

## 3. Estrutura de repositório sugerida

```
gestao-plus/
├── CLAUDE.md                 # contexto permanente do projeto (ver seção 4)
├── docs/
│   ├── roadmap.md            # cópia das fases deste plano
│   └── decisoes/             # ADRs curtos, um arquivo por decisão
├── backend/
│   ├── prisma/schema.prisma
│   ├── app/
│   │   ├── core/             # config, auth, tenancy (middleware de tenant_id)
│   │   ├── modules/
│   │   │   ├── catalogo/
│   │   │   ├── vendas/
│   │   │   ├── financeiro/
│   │   │   ├── documentos/
│   │   │   └── whitelabel/   # EmpresaConfig, EmpresaModulo
│   │   └── main.py
│   └── tests/
└── web/
    ├── app/                  # Next.js App Router
    ├── components/
    └── lib/theme/            # aplica EmpresaConfig em runtime
```

---

## 4. CLAUDE.md do projeto

Criar na raiz do repo, antes de qualquer código. Conteúdo mínimo:

```markdown
# Gestão+

Sistema white label de gestão para pequenos negócios (PDV, catálogo, financeiro, documentos).
Uma base única serve vários clientes; personalização é por configuração, nunca por fork.

## Regras invioláveis
- Toda tabela de negócio tem `tenant_id`. Nenhuma query roda sem filtro de tenant.
- Nada de lógica específica de cliente no código. Diferença entre clientes = linha em
  `EmpresaConfig` ou flag em `EmpresaModulo`.
- Funcionalidade nova nasce como módulo desligável, não como código sempre ativo.
- Português brasileiro nos nomes de domínio (Pedido, Cliente, Lancamento); inglês no resto.

## Stack
FastAPI + Prisma + PostgreSQL | Next.js (App Router) | WeasyPrint para PDF

## Comandos
- `make dev` — sobe backend + web
- `make test` — pytest + vitest
- `make migrate` — prisma migrate dev

## Antes de dar tarefa como pronta
Rodar `make test`. Nenhuma fase fecha com teste vermelho.
```

---

## 5. Roadmap por fases

Cada fase é uma unidade de trabalho fechada para o Claude Code. Não iniciar a próxima com a anterior vermelha.

### Fase 0 — Fundação e tenancy (1–2 semanas)

**Escopo:** scaffold do repo, `CLAUDE.md`, schema Prisma inicial (`Empresa`, `Usuario`, `UsuarioEmpresa`, `EmpresaConfig`, `EmpresaModulo`), autenticação, middleware de tenant, troca de empresa ativa.

**Critério de pronto:** um mesmo login acessa duas empresas de teste, troca entre elas pela interface, e nenhum dado vaza de uma para a outra — com teste automatizado provando o isolamento.

**Prompt inicial:**
> Leia o CLAUDE.md. Crie o scaffold do backend FastAPI + Prisma com PostgreSQL e o schema inicial com Empresa, Usuario, UsuarioEmpresa (N:N com papel), EmpresaConfig e EmpresaModulo. Implemente autenticação JWT e um middleware que injeta o tenant_id da empresa ativa em todas as queries. Escreva testes que provem que um usuário da Empresa A não consegue ler dados da Empresa B em nenhum endpoint.

---

### Fase 1 — Catálogo e PDV (2–3 semanas)

**Escopo:** CRUD de clientes, produtos e serviços; estoque com baixa automática; venda rápida com busca e leitor de código de barras; formas de pagamento (Pix, cartão, dinheiro, fiado); fila de pedidos em Kanban (portada da Espetaria).

**Critério de pronto:** fechar uma venda completa pela interface e ver o estoque baixar e o lançamento aparecer no financeiro, sem passo manual.

**Prompt inicial:**
> Leia o CLAUDE.md e o schema atual. Implemente o módulo `catalogo` (Cliente, Produto, Servico com estoque e codigo_barras) e o módulo `vendas` (Pedido, ItemPedido, Pagamento) com PDV. A baixa de estoque e a criação do lançamento financeiro acontecem na confirmação da venda, em transação única. Testes cobrindo: venda com estoque insuficiente, venda fiado, e rollback em falha no meio da transação.

---

### Fase 2 — Financeiro (2 semanas)

**Escopo:** lançamentos manuais e automáticos; categorias livres por empresa; lançamentos recorrentes com geração automática; gráficos por categoria.

**Critério de pronto:** um aluguel cadastrado como recorrente aparece sozinho no mês seguinte, sem relançamento manual — provado por teste que avança o relógio.

**Prompt inicial:**
> Implemente o módulo `financeiro`: Categoria (livre, por empresa, com cor e tipo receita/despesa) e LancamentoFinanceiro com suporte a recorrência (frequencia, proxima_ocorrencia). Crie o job que materializa as ocorrências. Testes com relógio congelado provando que a recorrência gera exatamente uma ocorrência por período e é idempotente se o job rodar duas vezes.

---

### Fase 3 — Documentos e assinatura (1–2 semanas)

**Escopo:** geração de orçamento, recibo e OS em PDF com a marca da empresa; assinatura digital simples (hash + carimbo vinculado à conta verificada); envio por WhatsApp.

**Critério de pronto:** um orçamento sai assinado, com a logo do cliente, e chega ao destinatário em menos de três toques.

**Prompt inicial:**
> Implemente o módulo `documentos`: templates de orçamento, recibo e OS renderizados com WeasyPrint, aplicando logo e cor primária vindas de EmpresaConfig. Assinatura = hash do conteúdo + timestamp + id da conta verificada, verificável depois. Teste: dois PDFs de empresas diferentes saem com marcas diferentes a partir do mesmo template.

---

### Fase 4 — White label e painel web (1–2 semanas)

**Escopo:** tela de configuração de marca (logo, cor, nome); aplicação do tema em runtime no Next.js; painel web com foco em financeiro e catálogo; respeito às flags de `EmpresaModulo` na navegação.

**Critério de pronto:** trocar a cor e a logo de uma empresa muda a aparência inteira sem deploy, e um módulo desligado some da navegação e retorna 403 na API.

**Prompt inicial:**
> Implemente o módulo `whitelabel` no backend e a camada de tema no Next.js: EmpresaConfig alimenta CSS custom properties aplicadas na raiz. A navegação e as rotas da API respeitam EmpresaModulo — módulo desligado não aparece e retorna 403. Teste end-to-end: duas empresas, dois temas, um módulo ligado só em uma.

---

### Fase 5 — Plataforma, monetização e onboarding (1–2 semanas)

**Escopo:** painel do fornecedor (admin de plataforma) para administrar o parque de
empresas; plano base + módulos contratados; cobrança mensal com baixa manual;
onboarding de cliente novo num formulário só.

O painel do fornecedor foi acrescentado ao escopo original em 12/09/2026: numa
arquitetura multitenant, vender para vários clientes sem um lugar de onde administrá-los
não fecha o modelo. Sem ele, subir um cliente exigiria mexer no banco — e o critério de
pronto diz explicitamente "sem tocar em código".

**Decisão de arquitetura que isto exigiu** (ADR 0014): admin de plataforma não é um
`TenantDB` sem filtro. É uma segunda camada, `PlataformaDB`, que atravessa tenants mas
só alcança administração — `Empresa`, `EmpresaConfig`, `EmpresaModulo`, `Usuario`,
`Plano`, `Assinatura`, `Cobranca`. Pedir `produto` ou `lancamentofinanceiro` levanta
erro. O fornecedor administra as empresas; não lê o negócio delas.

**Critério de pronto:** subir um cliente novo do zero ao primeiro uso em menos de 30
minutos, sem tocar em código — e um cliente comum não consegue nem descobrir que o
painel de plataforma existe.

**O que ficou fora:** integração com provedor de Pix. A cobrança é gerada e baixada
manualmente; conciliação automática é trabalho separado, com credencial de gateway.

---

## 5.1. Revisão das cinco fases (13/09/2026)

Simulação de um dia de operação contra a API rodando, no lugar de confiar na suíte.
**A lógica de negócio passou em tudo**: pagamento a menos recusado, estoque estourado
recusado, fiado sem cliente recusado, desconto maior que o total recusado, cancelamento
devolvendo estoque *e* desfazendo a receita, e nenhum vazamento entre tenants. O que
faltava era interface — a API estava completa e a tela chamava menos da metade dela
(ADR 0021). Fechado nesta revisão:

- Financeiro: lançamento manual com categoria e recorrência, quitar/reabrir, excluir
- Catálogo: edição dos três tipos e ajuste de estoque com motivo (o saldo só sabia descer)
- Documentos: emissão a partir de uma venda e botão de assinar
- Plataforma: verificação da conta do proprietário — sem ela ninguém assinava nada
- Início: abre com o dia de hoje e leva para a venda
- Tipografia numérica: tabular em vez de mono, e fim do falso-negrito (ADR 0020)

**Fechado depois desta revisão (13/09/2026):**

- **Painel de devedores** (`/painel/financeiro/devedores`, ADR 0022) — "A receber"
  virou link, cada cliente expande para as vendas que compõem a dívida, quita ali mesmo.
- **PDV**: nome do item do carrinho truncava em telas de 375px ("Espet…") — virou duas
  linhas (ADR 0024). Scanner e folha de pagamento abriam centralizados no monitor
  inteiro em vez de dentro da moldura de celular, em telas largas — corrigido preso à
  moldura (ADR 0023).

**O que continua fora, em ordem de falta:**

1. **Convite de usuário** — `UsuarioEmpresa` suporta vários papéis; não há como chamar
   um funcionário para a empresa pela tela.
2. **PWA** — sem manifest nem service worker; o PDV não instala nem abre offline.
3. **Importação de catálogo** — cadastrar cem produtos é cem vezes o formulário.
4. **Conciliação de Pix** — já estava fora do escopo da Fase 5, segue fora.

---

## 6. Primeiro cliente em produção

A espetaria entra como primeiro tenant real assim que a Fase 1 fechar — contrato já existe (R$3.000 setup + R$150/mês). A migração dela vira o teste de fogo do modelo white label: se precisar de código específico para a espetaria funcionar, o modelo falhou e a arquitetura precisa voltar uma casa.

---

## 7. Riscos a monitorar

- **Migrar a Espetaria no meio do desenvolvimento dela** pode atrasar a entrega combinada — isolar em fase própria, não misturar prazos.
- **Over-engineering da camada de módulos** é o risco mais provável trabalhando sozinho. Regra: só criar flag de módulo quando existir um segundo cliente querendo diferente.
- **Web app é o item mais fácil de empurrar** — não deixar bloquear o lançamento do mobile.
- **Escopo do "extra"** precisa estar no contrato desde o primeiro cliente, senão todo ajuste vira cortesia.

---

## 8. Como usar este plano com o Claude Code

1. Criar o repo e colar a seção 4 como `CLAUDE.md`
2. Copiar as fases (seção 5) para `docs/roadmap.md`
3. Abrir uma fase por vez: colar o prompt inicial, deixar rodar, revisar contra o critério de pronto
4. Registrar cada decisão de arquitetura em `docs/decisoes/` — vira insumo para a próxima fase
5. Não avançar de fase com teste vermelho
