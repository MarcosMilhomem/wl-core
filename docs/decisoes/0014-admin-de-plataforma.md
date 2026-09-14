# 0014 — Admin de plataforma: um segundo caminho de dados, não uma exceção no primeiro

Data: 2026-09-12 · Fase 5 · Status: aceita

## Contexto
O modelo é white label: um fornecedor vende a mesma base para várias empresas. Faltava
o lado do fornecedor — criar cliente, ligar módulos, suspender quem não pagou, ver
quem está ativo. Sem isso o critério de pronto da Fase 5 ("subir um cliente novo do zero
ao primeiro uso em menos de 30 minutos, sem tocar em código") não se cumpre.

O conflito é direto: a regra que sustenta o sistema diz que **nenhuma query roda sem
filtro de tenant**, e um admin de plataforma precisa justamente enxergar vários tenants.

## Decisão

### Não relaxar o `TenantDB`
A tentação seria dar ao `TenantDB` um modo "sem filtro" para o admin. Recusada: isso
transformaria a garantia mais forte do sistema numa condicional, e qualquer bug de
autorização passaria a vazar dados entre clientes.

`TenantDB` continua sem exceção alguma.

### Criar uma segunda camada, com superfície menor
`PlataformaDB` (`app/core/plataforma.py`) atravessa tenants, mas só alcança os modelos
de **administração**: `Empresa`, `EmpresaConfig`, `EmpresaModulo`, `Usuario`,
`UsuarioEmpresa`, `Plano`, `Assinatura`. Pedir `produto`, `pedido` ou
`lancamentofinanceiro` levanta erro.

Isto é o ponto central da decisão: **o fornecedor administra as empresas; não lê o
negócio delas.** Quantos pedidos a espetaria fez ontem, quanto ela faturou, quem são os
clientes dela — nada disso passa pelo painel de plataforma. A restrição é estrutural,
não uma promessa: o acesso é recusado pela camada, não evitado por disciplina.

Quando o suporte precisar mesmo olhar dados de um cliente, o caminho é ser convidado
para a empresa como usuário, com o consentimento dela e o rastro em `UsuarioEmpresa`.

### Identidade separada do vínculo com empresa
`Usuario.plataformaAdmin` é uma flag booleana, fora de `UsuarioEmpresa`. Um admin de
plataforma não é "dono de todas as empresas" — é outro tipo de ator.

O token carrega `plat: true` como claim próprio, e as rotas `/plataforma/*` exigem esse
claim. Um token comum, ainda que de PROPRIETARIO, não abre nenhuma delas.

A flag só é concedida no banco, por quem administra a instalação. Não existe rota que
promova alguém a admin de plataforma: uma escalada de privilégio por API seria o pior
buraco possível neste desenho.

### Toda ação fica registrada
`LogPlataforma` grava ação, empresa alvo, autor e o momento. Ação de administração
sobre a empresa de um cliente, sem rastro, é o tipo de coisa que só se descobre quando
alguém reclama.

## Consequência
- O isolamento entre clientes continua valendo sem exceção para todo o código de negócio.
- A superfície cross-tenant é pequena, explícita e testável — e tem testes que provam
  que ela recusa os modelos de negócio.
- O fornecedor consegue operar o parque sem ler o negócio de ninguém.
- Custo: duas camadas de acesso a dados para manter. Aceito — a alternativa era uma
  camada com um interruptor que desliga a própria garantia.
