# Gestão+

Sistema white label de gestão para pequenos negócios (PDV, catálogo, financeiro, documentos).
Uma base única serve vários clientes; personalização é por configuração, nunca por fork.

## Regras invioláveis
- Toda tabela de negócio tem `tenant_id`. Nenhuma query roda sem filtro de tenant.
- Nada de lógica específica de cliente no código. Diferença entre clientes = linha em
  `EmpresaConfig` ou flag em `EmpresaModulo`.
- Funcionalidade nova nasce como módulo desligável, não como código sempre ativo.
- Português brasileiro nos nomes de domínio (Pedido, Cliente, Lancamento); inglês no resto.
- Nenhum componente escreve hex direto: lê token de `web/app/tokens.css`.
  Cores semânticas (sucesso, erro, aviso) nunca herdam a marca.

## Stack
FastAPI + Prisma + PostgreSQL | Next.js (App Router) | WeasyPrint para PDF

## Tempo
Nada de domínio chama `datetime.now()`. Use `app/core/relogio.py` (`agora()`, `hoje()`),
que os testes congelam com `congelado_em(...)`. Regra sobre o tempo que lê o relógio do
sistema só pode ser verificada esperando o tempo passar.

## Acesso a dados
Módulos de negócio nunca falam com o Prisma direto. Falam com `TenantDB`
(`app/core/tenancy.py`), que injeta `tenant_id` em todo `where` e todo `data`.
Um modelo com `tenant_id` que não esteja em `TENANT_SCOPED_MODELS` é bug.

## Comandos
Entrypoint real é `./dev.sh` (Git Bash no Windows); o `Makefile` só encaminha.
- `./dev.sh setup` — venv, dependências, `prisma generate`, `npm install`
- `./dev.sh dev` — sobe backend (8000) + web (3000)
- `./dev.sh test` — pytest + vitest
- `./dev.sh migrate` — prisma migrate dev
- `./dev.sh db-test` — aplica o schema no banco de teste

`prisma generate` só funciona com `backend/.venv/Scripts` no PATH — `dev.sh` cuida disso.

## Testes de integração
Os testes marcados `integracao` pulam sem `GESTAO_TEST_DATABASE_URL` apontando para um
Postgres descartável (eles TRUNCAM tabelas). Pular não é passar: antes de fechar fase,
rodar com o banco configurado.

## Documentos
- `docs/roadmap.md` — fases e critérios de pronto
- `docs/design-system.md` — tokens, componentes, anatomia de tela
- `docs/decisoes/` — ADRs curtos, um por decisão

## Antes de dar tarefa como pronta
Rodar `make test`. Nenhuma fase fecha com teste vermelho.
