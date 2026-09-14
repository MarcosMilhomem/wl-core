# Gestão+

Sistema white label de gestão para pequenos negócios: PDV, catálogo, financeiro e
documentos. Uma base única serve vários clientes — personalização é configuração,
nunca fork.

Contexto de trabalho: [CLAUDE.md](CLAUDE.md) · Fases: [docs/roadmap.md](docs/roadmap.md) ·
Design: [docs/design-system.md](docs/design-system.md) · Decisões: [docs/decisoes/](docs/decisoes/)

## Rodando

Uma vez só, para preparar o banco (cria os bancos, escreve `backend/.env`, aplica o
schema e roda os testes):

```bash
PGSENHA='sua-senha-do-postgres' ./bootstrap.sh
```

Depois, sempre que quiser subir:

```bash
./dev.sh dev
```

Backend em `http://localhost:8000` (docs em `/docs`), web em `http://localhost:3000`.
Na primeira vez, abra `/registro` para criar a conta e a empresa.

### Troca de senha

`/trocar-senha` — obrigatória enquanto a conta usar a senha provisória entregue pelo
onboarding do fornecedor (`plataforma.criar_cliente`); voluntária a qualquer momento via
Configurações → Conta. Ver ADR 0016.

### Tela de venda

`/venda` é o PDV: busca, leitor de código de barras (câmera ou leitor USB), carrinho e
pagamento. Segue a anatomia mobile do design system — use no celular.

A câmera exige HTTPS ou localhost. Acessando o dev server pelo IP do celular, o
navegador bloqueia a câmera e a digitação manual do código continua funcionando.

### Painel do fornecedor

`/plataforma` administra o parque de empresas clientes (criar, suspender, ligar módulos,
cobrar). Só abre para quem tem a flag de admin de plataforma, concedida no banco — não
existe rota que promova ninguém:

```bash
cd backend && ./.venv/Scripts/python -m app.promover_admin seu@email.com
```

Depois, saia e entre de novo: o token precisa ser emitido já com o claim.

Se preferir fazer à mão: `./dev.sh setup`, copie `backend/.env.example` para
`backend/.env`, preencha as URLs e rode `./dev.sh migrate`.

## PDF

A geração de PDF usa WeasyPrint, que precisa de bibliotecas de sistema:

- **Windows:** instale o [GTK runtime](https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer)
- **Debian/Ubuntu:** `apt install libpango-1.0-0 libpangoft2-1.0-0 libcairo2`

Sem elas, `/documentos/{id}/pdf` responde com erro explicativo e
`/documentos/{id}/html` continua funcionando — é o mesmo conteúdo.

## Testes

```bash
./dev.sh test
```

O job de recorrência roda por cron, uma vez ao dia:

```bash
cd backend && ./.venv/Scripts/python -m app.modules.financeiro.job
```

Os testes de isolamento de tenant rodam sem banco (fake em memória). Os de integração
exigem um Postgres descartável:

```bash
export GESTAO_TEST_DATABASE_URL="postgresql://postgres:SENHA@localhost:5432/gestao_plus_test"
./dev.sh db-test
./dev.sh test
```

## Estado

| Fase | Escopo | Estado |
|---|---|---|
| 0 | Fundação, auth, tenancy, white label | implementada — verificada contra Postgres real |
| 1 | Catálogo, PDV, estoque, Kanban | implementada — verificada contra Postgres real; tela de venda em `/venda` |
| 2 | Financeiro: categorias, recorrência, resumo | implementada — verificada contra Postgres real |
| 3 | Documentos, assinatura, compartilhamento | implementada — verificada contra Postgres real; PDF exige GTK |
| 4 | Painel web, tema em runtime, módulos | implementada — verificada contra Postgres real |
| 5 | Plataforma, planos, cobrança, onboarding | implementada — verificada contra Postgres real; integração com Pix fora do escopo |
