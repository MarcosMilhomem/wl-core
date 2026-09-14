"""Job diário de recorrência.

Roda para todas as empresas com o módulo financeiro ligado. Cada empresa é processada
no seu próprio `TenantDB` — o job é código de plataforma, mas a escrita continua presa
a um tenant de cada vez, como qualquer outra.

Uso:
    python -m app.modules.financeiro.job [AAAA-MM-DD]

Falha de uma empresa não derruba as outras: o job segue e relata no fim.
"""
from __future__ import annotations

import asyncio
import logging
import sys
from dataclasses import dataclass, field
from datetime import date

from app.core.relogio import hoje
from app.core.tenancy import TenantDB
from app.modules.financeiro.service import materializar_recorrencias

log = logging.getLogger(__name__)


@dataclass
class Resultado:
    ate: date
    empresas: int = 0
    geradas: int = 0
    falhas: list[tuple[str, str]] = field(default_factory=list)


async def rodar(prisma, ate: date | None = None) -> Resultado:
    ate = ate or hoje()
    resultado = Resultado(ate=ate)

    ligados = await prisma.empresamodulo.find_many(where={"modulo": "financeiro", "ativo": True})
    for flag in ligados:
        resultado.empresas += 1
        try:
            saida = await materializar_recorrencias(TenantDB(prisma, flag.tenantId), ate)
            resultado.geradas += saida.geradas
        except Exception as erro:  # uma empresa quebrada não cancela o resto do parque
            log.exception("recorrência falhou para o tenant %s", flag.tenantId)
            resultado.falhas.append((flag.tenantId, str(erro)))

    return resultado


async def _main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ate = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None

    from app.core.db import conexao

    async with conexao() as prisma:
        r = await rodar(prisma, ate)

    log.info(
        "recorrência até %s: %d ocorrência(s) em %d empresa(s), %d falha(s)",
        r.ate,
        r.geradas,
        r.empresas,
        len(r.falhas),
    )
    for tenant, erro in r.falhas:
        log.error("tenant %s: %s", tenant, erro)
    return 1 if r.falhas else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
