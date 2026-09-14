# 0001 — O tenant vive no token, não no request

Data: 2026-09-12 · Fase 0 · Status: aceita

## Contexto
O tenant ativo precisa chegar a toda query. As opções eram header (`X-Empresa-Id`),
campo no body, ou claim no JWT.

## Decisão
O `tenant_id` é um claim assinado (`tid`) no access token. Trocar de empresa emite um
token novo via `POST /auth/empresa-ativa`, que confere o vínculo em `UsuarioEmpresa`
antes de assinar.

## Consequência
- Não existe caminho em que o cliente escolha o tenant sem passar pela conferência.
- Um token forjado precisa da chave de assinatura; sem ela morre em 401.
- Custo: dois tokens válidos ao mesmo tempo durante a troca, cada um preso à sua empresa.
  Aceitável — nenhum token carrega duas empresas.

## Alternativa descartada
Header `X-Empresa-Id`: transfere a decisão de tenant para o cliente e exige conferir o
vínculo a cada request. Uma rota que esquecesse a conferência viraria vazamento.
