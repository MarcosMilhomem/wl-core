"""Concede ou revoga a flag de admin de plataforma.

Existe como script de linha de comando, e não como rota, de propósito: uma API que
promove alguém a administrador do parque seria o pior buraco deste desenho (ADR 0014).
Quem roda isto já tem acesso ao banco.

Uso:
    python -m app.promover_admin email@exemplo.com
    python -m app.promover_admin email@exemplo.com --revogar
"""
from __future__ import annotations

import asyncio
import sys


async def _main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2

    email = sys.argv[1].lower()
    revogar = "--revogar" in sys.argv

    from app.core.db import conexao

    async with conexao() as prisma:
        usuario = await prisma.usuario.find_unique(where={"email": email})
        if usuario is None:
            print(f"erro: nenhum usuário com o e-mail {email}")
            return 1

        await prisma.usuario.update(
            where={"email": email}, data={"plataformaAdmin": not revogar}
        )

    acao = "revogado de" if revogar else "concedido a"
    print(f"acesso de plataforma {acao} {email} ({usuario.nome})")
    if not revogar:
        print("saia e entre de novo: o token precisa ser emitido já com o claim.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
