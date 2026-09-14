"""A trava que impede os testes de truncar um banco que não seja descartável.

Este arquivo protege os outros: se a checagem quebrar numa refatoração, é aqui que
aparece — não num banco de produção vazio.
"""
import pytest

from tests.conftest import BancoDeTestePerigoso, conferir_descartavel


def test_aceita_banco_de_teste_local():
    conferir_descartavel("postgresql://postgres:x@localhost:5432/gestao_plus_test")
    conferir_descartavel("postgresql://postgres:x@127.0.0.1:5432/meu_test_db")


def test_recusa_banco_de_desenvolvimento_mesmo_local():
    # Sem 'test' no nome: é o banco onde o desenvolvedor tem os dados com que trabalha.
    with pytest.raises(BancoDeTestePerigoso, match="não parece de teste"):
        conferir_descartavel("postgresql://postgres:x@localhost:5432/gestao_plus")


def test_recusa_host_remoto_ainda_que_o_nome_diga_test():
    # O caso que motivou a trava: uma URL de Supabase colada na variável errada.
    with pytest.raises(BancoDeTestePerigoso, match="host remoto"):
        conferir_descartavel(
            "postgresql://postgres:x@db.kkeulveasoypaojzqcje.supabase.co:5432/postgres_test"
        )


def test_recusa_producao_remota():
    with pytest.raises(BancoDeTestePerigoso):
        conferir_descartavel("postgresql://user:x@prod.exemplo.com:5432/gestao_plus")


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://postgres:x@localhost:5432/gestao_plus_test",
        "postgresql://postgres:x@host.docker.internal:5432/app_test",
    ],
)
def test_hosts_locais_conhecidos_passam(url):
    conferir_descartavel(url)
