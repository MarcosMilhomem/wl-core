"""CORS de desenvolvimento: a porta do `npm run dev` muda toda hora.

Quando a 3000 está ocupada (por outro processo, outra sessão), o Next sobe em 3001,
3002... Uma lista fixa de origens nunca alcança a porta certa a tempo — o navegador
recusa o preflight (`OPTIONS`) com 400 e o app mostra "Não foi possível entrar", sem
nenhuma pista de que o problema é CORS (isso só aparece no console do navegador).
`cors_origin_regex` existe para que a porta nunca importe, contanto que seja local.
"""
import re

from app.core.config import Settings

REGEX = re.compile(Settings().cors_origin_regex or "")


def test_aceita_localhost_em_qualquer_porta():
    for porta in ("3000", "3001", "3002", "53912"):
        assert REGEX.match(f"http://localhost:{porta}")


def test_aceita_127_0_0_1_em_qualquer_porta():
    for porta in ("3000", "3001", "8080"):
        assert REGEX.match(f"http://127.0.0.1:{porta}")


def test_aceita_sem_porta_tambem():
    # `npm run dev` na porta 80 num proxy local não teria ":porta" na origem.
    assert REGEX.match("http://localhost")


def test_recusa_origem_de_fora():
    # Nunca vale para produção: outro domínio, outro host, não é "a mesma máquina".
    assert not REGEX.match("http://evil.example.com")
    assert not REGEX.match("https://gestaoplus.com.br")
    assert not REGEX.match("http://localhost.evil.com")
