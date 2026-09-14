# 0013 — Módulo desligado esconde no cliente e recusa no servidor

Data: 2026-09-12 · Fase 4 · Status: aceita

## Contexto
"Módulo desligado some da navegação e retorna 403 na API" são duas afirmações, e é
tentador implementar só a primeira — some da tela, ninguém clica.

## Decisão
As duas, em camadas independentes:

- **Servidor:** `exige_modulo(nome)` é dependência do router inteiro. Toda rota do
  módulo responde 403 com "não contratado", sem exceção. Esta é a camada que vale.
- **Cliente:** `itensVisiveis()` filtra a navegação e `rotaBloqueada()` cobre quem chegou
  por URL direta, mostrando uma explicação em vez de um erro cru.

O cliente é conveniência; nenhuma decisão de acesso depende dele.

## Detalhe que um teste pegou
`/painel` é prefixo de toda sub-rota do painel, então o item "Início" acendia em
qualquer página. Itens de navegação ganharam `exato: true` para a raiz. O teste
`itemAtivo` existia antes do bug aparecer em tela — foi ele que achou.

## Início e Configurações nunca somem
Não dependem de módulo. O primeiro é a porta de entrada; o segundo é onde se religa o
que foi desligado. Esconder qualquer um deixaria a empresa sem saída.
