# 0025 — CORS por regex em dev: a porta muda, a origem não pode importar

Data: 2026-09-13 · Correção · Status: aceita

## Contexto
Usuário reportou que não conseguia criar conta nem entrar — erro genérico "Não foi
possível criar a conta." O log do backend mostrou a causa real: preflight (`OPTIONS`)
em `/auth/registro` e `/auth/login` voltando **400 Bad Request**, 19 vezes seguidas.

`CORSMiddleware` do Starlette responde 400 a um preflight cuja origem não está na
lista permitida — e a `cors_origins` fixa (`["http://localhost:3000", "http://127.0.0.1:3000"]`,
ADR anterior) só cobre a porta 3000. O `npm run dev` do usuário quase certamente subiu
em outra porta (3001, 3002...) porque a 3000 já estava ocupada por outra sessão de
desenvolvimento rodando neste mesmo projeto — e uma lista fixa de origem nunca alcança
uma porta que muda a cada vez que alguém já está com a 3000 tomada.

O sintoma no navegador não aponta pra CORS: o `fetch` falha, `lib/api.ts` não sabe
distinguir "servidor recusou por CORS" de "servidor fora do ar", e a tela mostra a
mensagem genérica de fallback. A pista real só aparece no console do navegador ou,
como aqui, no log do servidor.

## Decisão
`Settings` ganhou `cors_origin_regex`, aplicado via `CORSMiddleware(allow_origin_regex=...)`
ao lado de `allow_origins` (os dois coexistem: `allow_origins` é a lista fixa que vale
inclusive em produção; `allow_origin_regex` cobre `localhost`/`127.0.0.1` em **qualquer**
porta, e existe só para o ambiente de desenvolvimento).

```python
cors_origin_regex: str | None = r"^https?://(localhost|127\\.0\\.0\\.1)(:\\d+)?$"
```

`None` desliga a regra — é o que a produção faz via `.env`, porque lá a origem real
(o domínio do painel do cliente) não é `localhost` e não deve aceitar qualquer porta de
qualquer coisa.

## Consequências
- A porta do `npm run dev` deixa de importar: 3000, 3001, 53912, tanto faz, contanto
  que seja `localhost` ou `127.0.0.1`.
- `tests/test_cors.py`: a regex aceita `localhost`/`127.0.0.1` em qualquer porta e
  recusa origem de fora (`evil.example.com`, e o caso de pegadinha
  `localhost.evil.com`, que a regex ancorada com `$` recusa corretamente).
- Continua valendo o que a ADR anterior já cobria: `127.0.0.1:3000` explícito na lista
  fixa, para quando `cors_origin_regex` estiver desligado (produção com domínio local).
