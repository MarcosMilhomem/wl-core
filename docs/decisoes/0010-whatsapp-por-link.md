# 0010 — WhatsApp por link, não por envio automático

Data: 2026-09-12 · Fase 3 · Status: aceita

## Contexto
O escopo pede "envio por WhatsApp" e o critério de pronto fala em "menos de três toques".

## Decisão
A API monta o link `wa.me` com a mensagem pronta (saudação, tipo, número, valor, link do
PDF) e devolve. Quem aperta enviar é a pessoa, vendo o texto antes.

## Por quê
- Enviar sozinho exigiria a API de negócios do WhatsApp: paga, com aprovação prévia de
  template e número verificado. Isso é módulo extra, não base.
- Mandar mensagem em nome do cliente sem ele ver o texto é o tipo de automação que
  queima a relação dele com o cliente final dele.

Três toques continuam de pé: emitir, assinar, compartilhar — o último abre o WhatsApp
com tudo escrito.

## Consequência
Sem registro de entrega dentro do sistema. Se algum cliente exigir comprovante de envio,
vira módulo pago com a API oficial.
