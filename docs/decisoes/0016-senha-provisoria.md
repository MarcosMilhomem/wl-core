# 0016 — Senha provisória é um estado, não uma convenção

Data: 2026-09-13 · Fase 5 (buraco fechado) · Status: aceita

## Contexto
O onboarding do fornecedor (Fase 5, ADR 0014) entrega ao cliente uma "senha
provisória" combinada por fora do sistema. Até aqui, nada distinguia essa senha de uma
senha comum: não existia rota para trocá-la, nem forma de a interface saber que
deveria insistir na troca. Uma provisória que nunca é trocada é uma senha conhecida
por terceiros — o fornecedor viu ou digitou essa senha para entregá-la.

## Decisão
`Usuario.senhaProvisoria` (booleano) e `senhaAlteradaEm` no schema. Nasce `true` só
quando a conta é criada pelo onboarding (`plataforma.service.criar_cliente`); o
autocadastro (`auth.service.registrar`) nasce `false`, porque a pessoa escolheu a
própria senha.

`PUT /auth/senha` exige a senha atual (mesmo raciocínio do login: não há como trocar
sem provar que já é dono da conta), recusa senha nova igual à atual, e ao suceder
zera a flag para sempre — mesmo que o usuário troque de novo depois, aquela senha já
deixou de ser a entregue pelo fornecedor.

No frontend, um hook único (`useExigirSenhaDefinitiva`) é chamado pelos três layouts
de área autenticada — painel, plataforma, venda — e redireciona para `/trocar-senha`
enquanto a flag for `true`. Um hook central em vez de três cópias porque a regra não
pode se dessincronizar entre as áreas: bastaria esquecer um layout para abrir uma
brecha.

## Por que não forçar no backend também
A API não recusa outras rotas com senha provisória — só a interface impede a
navegação. Forçar no backend exigiria ou uma exceção especial em todo endpoint, ou uma
dependência nova replicada em cada router, contra a regra de que módulo de negócio não
sabe de identidade além do que `TenantDB`/`Identidade` já entregam. O risco aceito:
alguém falando direto com a API (não pela interface) pode continuar usando a senha
provisória indefinidamente. Aceitável porque o público real é a interface web; se um
cliente automatizar chamadas à API, presume-se que ele mesmo geriu a própria senha.

## Consequência
- Buraco do onboarding fechado: a "senha provisória" citada em `ContaCriadaOut` desde
  a Fase 5 finalmente tem para onde ir.
- 8 testes de serviço (`FakePrisma`, sem banco) e 7 de integração (API real, ainda
  pulando por falta de Postgres) cobrem o fluxo.
- Efeito colateral bom: a generalização de `RELACOES` no `FakePrisma` (de um dicionário
  global por nome de campo para `"id:<campo>"` por modelo) corrigiu um bug latente —
  `usuarioempresa.include({"empresa": True})` quebrava com `KeyError` antes deste
  trabalho, só não aparecia porque nenhum teste unitário exercitava esse caminho.
