"""Infra dos testes de integração.

Pulam sozinhos quando não há Postgres de teste: `GESTAO_TEST_DATABASE_URL` ausente
significa "não dá para provar isso aqui", nunca "passou".
"""
from __future__ import annotations

import os
from urllib.parse import urlparse

import pytest

TEST_DB_ENV = "GESTAO_TEST_DATABASE_URL"

#: Hosts em que um banco descartável é plausível. Qualquer outro é tratado como
#: remoto e recusado — ver `conferir_descartavel`.
HOSTS_LOCAIS = {"localhost", "127.0.0.1", "::1", "db", "postgres", "host.docker.internal"}


class BancoDeTestePerigoso(RuntimeError):
    """A URL de teste não parece apontar para um banco descartável."""


def conferir_descartavel(url: str) -> None:
    """Recusa rodar contra um banco que não seja claramente de teste.

    Estes testes dão TRUNCATE em quinze tabelas antes de cada caso. Uma variável de
    ambiente trocada por engano — um `.env` de produção, uma URL de Supabase colada no
    terminal errado — apagaria dados reais em silêncio, e o custo de errar aqui é alto
    demais para depender de atenção.

    Duas condições, ambas obrigatórias: o banco tem de se chamar algo com `test`, e o
    host tem de ser local. A primeira sozinha não basta (existe banco de teste remoto
    compartilhado); a segunda sozinha também não (o banco de desenvolvimento é local).
    """
    partes = urlparse(url)
    banco = (partes.path or "").lstrip("/")
    host = (partes.hostname or "").lower()

    if "test" not in banco.lower():
        raise BancoDeTestePerigoso(
            f"{TEST_DB_ENV} aponta para o banco {banco!r}, que não parece de teste. "
            "Use um banco descartável com 'test' no nome (ex.: gestao_plus_test) — "
            "os testes truncam todas as tabelas."
        )
    if host not in HOSTS_LOCAIS:
        raise BancoDeTestePerigoso(
            f"{TEST_DB_ENV} aponta para o host remoto {host!r}. Os testes truncam todas "
            "as tabelas; rode contra um Postgres local. Se este host é mesmo descartável, "
            f"acrescente-o a HOSTS_LOCAIS em {__file__}."
        )


def pytest_collection_modifyitems(config, items):
    url = os.getenv(TEST_DB_ENV)
    if url:
        # Falha na coleta, antes de qualquer conexão: se a URL for perigosa, nenhum
        # teste chega a abrir transação. `UsageError` porque isto é erro de uso, não
        # defeito do código — a mensagem sai limpa, sem stack trace de INTERNALERROR.
        try:
            conferir_descartavel(url)
        except BancoDeTestePerigoso as erro:
            raise pytest.UsageError(f"\n\n  {erro}\n") from None
        return
    pular = pytest.mark.skip(
        reason=f"defina {TEST_DB_ENV} (Postgres de teste) para rodar os testes de integração"
    )
    for item in items:
        if "integracao" in item.keywords:
            item.add_marker(pular)


@pytest.fixture(scope="session")
def _database_url() -> str:
    url = os.environ[TEST_DB_ENV]
    conferir_descartavel(url)
    # DATABASE_URL é o que o Prisma lê; apontamos para o banco de teste durante a sessão.
    os.environ["DATABASE_URL"] = url
    return url


@pytest.fixture
async def api(_database_url):
    """App real, banco real, tabelas limpas antes de cada teste."""
    import httpx
    from prisma import Prisma

    from app.core.config import get_settings
    from app.core.db import set_prisma
    from app.main import criar_app

    get_settings.cache_clear()
    prisma = Prisma()
    await prisma.connect()
    set_prisma(prisma)

    # Uma tabela nova que não entre aqui deixa resíduo entre testes; o CASCADE cobre as
    # dependências, mas listar explicitamente mantém a limpeza previsível.
    tabelas = (
        "log_plataforma",
        "cobranca",
        "assinatura",
        "plano",
        "documento",
        "lancamento_financeiro",
        "categoria",
        "movimento_estoque",
        "pagamento",
        "item_pedido",
        "pedido",
        "produto",
        "servico",
        "cliente",
        "empresa_modulo",
        "empresa_config",
        "usuario_empresa",
        "usuario",
        "empresa",
    )
    await prisma.execute_raw(
        "TRUNCATE TABLE " + ", ".join(f'"{t}"' for t in tabelas) + " CASCADE"
    )

    app = criar_app()
    app.router.lifespan_context = _sem_lifespan  # a conexão já é gerida aqui
    transporte = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transporte, base_url="http://teste") as cliente:
        yield cliente

    set_prisma(None)
    await prisma.disconnect()


from contextlib import asynccontextmanager  # noqa: E402


@asynccontextmanager
async def _sem_lifespan(_app):
    yield
