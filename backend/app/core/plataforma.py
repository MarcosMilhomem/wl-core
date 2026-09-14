"""Acesso de plataforma: atravessa tenants, mas só alcança administração.

Contrapartida do `TenantDB`. Enquanto aquele prende tudo a uma empresa, este enxerga
todas — e por isso tem a superfície reduzida de propósito.

A regra que define esta camada: **o fornecedor administra as empresas; não lê o negócio
delas.** Quanto a espetaria faturou, quem são os clientes dela, o que vendeu ontem —
nada disso passa por aqui. Pedir `produto`, `pedido` ou `lancamentofinanceiro` levanta
erro, e existe teste provando que levanta.

Quando o suporte precisar mesmo olhar dados de um cliente, o caminho é ser convidado
para a empresa como usuário, com consentimento e rastro em `UsuarioEmpresa`.

Ver ADR 0014.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from prisma import Prisma

#: O que a administração do parque alcança.
MODELOS_ADMINISTRACAO: set[str] = {
    "empresa",
    "empresaconfig",
    "empresamodulo",
    "usuario",
    "usuarioempresa",
    "plano",
    "assinatura",
    "cobranca",
    "logplataforma",
}

#: O que ela nunca alcança. Listado explicitamente para que a recusa tenha uma mensagem
#: útil, e para que acrescentar modelo de negócio novo sem pensar nisso derrube o teste.
MODELOS_DE_NEGOCIO: set[str] = {
    "cliente",
    "produto",
    "servico",
    "pedido",
    "itempedido",
    "pagamento",
    "movimentoestoque",
    "categoria",
    "lancamentofinanceiro",
    "documento",
}


class AcessoDePlataformaNegado(RuntimeError):
    """Tentativa de alcançar dado de negócio de um cliente pela camada de plataforma."""


class PlataformaDB:
    """Ponto de entrada das rotas `/plataforma/*`."""

    def __init__(self, prisma: "Prisma") -> None:
        self._prisma = prisma

    def __getattr__(self, nome: str) -> Any:
        if nome in MODELOS_DE_NEGOCIO:
            raise AcessoDePlataformaNegado(
                f"{nome!r} é dado de negócio do cliente e não é acessível pela plataforma. "
                "Para dar suporte, peça para ser incluído na empresa como usuário."
            )
        if nome not in MODELOS_ADMINISTRACAO:
            raise AcessoDePlataformaNegado(
                f"modelo {nome!r} não declarado em MODELOS_ADMINISTRACAO"
            )
        return getattr(self._prisma, nome)

    @property
    def raw(self) -> "Prisma":
        """Para transação e SQL bruto. Toda chamada aqui contorna a whitelist acima e
        deve ser justificada na revisão."""
        return self._prisma
