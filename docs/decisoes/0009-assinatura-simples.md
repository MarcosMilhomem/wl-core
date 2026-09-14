# 0009 — Assinatura por hash, e o que ela não promete

Data: 2026-09-12 · Fase 3 · Status: aceita

## Contexto
O roadmap coloca ICP-Brasil fora da base. Ainda assim, orçamento, recibo e OS precisam
de alguma garantia de que o documento não foi alterado depois de emitido.

## Decisão
Assinatura = SHA-256 sobre uma serialização canônica de tudo que define o documento
(tenant, tipo, número, título, conteúdo, autor e instante), gravada junto com o autor e
a data. Verificar = recalcular e comparar.

Só assina quem tem conta verificada. O valor da assinatura vem de estar presa a uma
identidade confirmada; permitir conta não verificada esvaziaria a garantia.

`sort_keys` na serialização não é detalhe: sem ele, a ordem das chaves de um dicionário
mudaria o hash e um documento intocado passaria a falhar na verificação.

## O que garante
- Alterar conteúdo, título, número ou autor depois de assinado faz a verificação acusar.
- A autoria fica presa ao mesmo hash: não dá para trocar quem assinou sem invalidar.

## O que NÃO garante
Validade jurídica perante terceiros que não confiam neste sistema. Quem controla o banco
pode reassinar um documento adulterado com um hash novo — o que a verificação detecta é
adulteração *sem* reassinatura. Isso cobre o caso real (erro, edição indevida, disputa
sobre o que foi combinado), não fraude do próprio operador.

ICP-Brasil continua sendo módulo pago, como o roadmap definiu.
