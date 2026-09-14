# 0002 — Isolamento por camada de acesso, não por disciplina

Data: 2026-09-12 · Fase 0 · Status: aceita

## Contexto
A regra "nenhuma query roda sem filtro de tenant" não pode depender de cada módulo
lembrar de escrever o `where`. O `prisma-client-py` não tem middleware de query.

## Decisão
Módulos de negócio recebem `TenantDB` (`app/core/tenancy.py`), que:
- injeta `tenantId` em todo `where` e carimba em todo `data`;
- traduz `find_unique` para `find_first` com tenant — não existe leitura por id que
  atravesse empresa;
- confere posse antes de `update`/`delete` por chave única (Prisma não aceita filtro
  extra nessas operações);
- recusa modelo não declarado em `TENANT_SCOPED_MODELS`.

Acesso cross-tenant legítimo (login, troca de empresa) passa por `TenantDB.raw`, que é
explícito e aparece no diff.

## Consequência
- Esquecer o filtro deixa de ser possível: vira `AttributeError` ou `TenantScopeError`.
- Dois testes de guarda leem o `schema.prisma` e quebram se um modelo novo com
  `tenant_id` não for declarado.
- Custo: `update`/`delete` por id fazem uma leitura a mais. Aceitável.

## Nota sobre a stack
`prisma-client-py` é a peça mais frágil do conjunto: exige `prisma generate` com o
`.venv/Scripts` no PATH e tem manutenção lenta. O `TenantDB` isola os módulos de negócio
do cliente Prisma, então uma troca futura por SQLAlchemy fica contida nesta camada.
