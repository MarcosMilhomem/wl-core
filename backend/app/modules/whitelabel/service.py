"""Marca e módulos da empresa ativa. Nenhuma regra aqui olha *qual* empresa é —
se precisar de um `if empresa == X`, o modelo white label falhou."""
from __future__ import annotations

from fastapi import HTTPException, status

from app.core.tenancy import TenantDB
from app.modules.whitelabel.schemas import MarcaIn, MarcaOut, ModuloOut

#: Módulos que a base conhece. Fora desta lista é módulo extra, orçado à parte.
MODULOS_CONHECIDOS = {"catalogo", "vendas", "financeiro", "documentos"}


async def ler_marca(db: TenantDB) -> MarcaOut:
    cfg = await db.empresaconfig.find_first()
    if cfg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa sem configuração de marca")
    return MarcaOut(
        nome_exibicao=cfg.nomeExibicao,
        logo_url=cfg.logoUrl,
        brand_accent=cfg.brandAccent,
        brand_accent_soft=cfg.brandAccentSoft,
        brand_on_accent=cfg.brandOnAccent,
    )


async def salvar_marca(db: TenantDB, dados: MarcaIn) -> MarcaOut:
    campos = {
        "nomeExibicao": dados.nome_exibicao,
        "logoUrl": dados.logo_url,
        "brandAccent": dados.brand_accent,
        "brandAccentSoft": dados.brand_accent_soft,
        "brandOnAccent": dados.brand_on_accent,
    }
    patch = {k: v for k, v in campos.items() if v is not None}
    if not patch:
        return await ler_marca(db)

    cfg = await db.empresaconfig.find_first()
    if cfg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa sem configuração de marca")
    await db.empresaconfig.update(where={"id": cfg.id}, data=patch)
    return await ler_marca(db)


async def listar_modulos(db: TenantDB) -> list[ModuloOut]:
    linhas = await db.empresamodulo.find_many()
    ligados = {l.modulo: l.ativo for l in linhas}
    # Ausência de linha = desligado. A resposta lista todos os módulos da base para
    # que a navegação do web saiba o que esconder sem adivinhar.
    return [ModuloOut(modulo=m, ativo=ligados.get(m, False)) for m in sorted(MODULOS_CONHECIDOS)]


async def definir_modulo(db: TenantDB, modulo: str, ativo: bool) -> ModuloOut:
    if modulo not in MODULOS_CONHECIDOS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Módulo '{modulo}' não existe na base")
    existente = await db.empresamodulo.find_first(where={"modulo": modulo})
    if existente is None:
        await db.empresamodulo.create(data={"modulo": modulo, "ativo": ativo})
    else:
        await db.empresamodulo.update(where={"id": existente.id}, data={"ativo": ativo})
    return ModuloOut(modulo=modulo, ativo=ativo)
