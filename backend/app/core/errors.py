"""Erros de domínio traduzidos para HTTP num único lugar."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.tenancy import RegistroForaDoTenant, TenantScopeError


def registrar_handlers(app: FastAPI) -> None:
    @app.exception_handler(RegistroForaDoTenant)
    async def _fora_do_tenant(_: Request, __: RegistroForaDoTenant) -> JSONResponse:
        # 404 e não 403: confirmar a existência do registro já vazaria informação.
        return JSONResponse(status_code=404, content={"detalhe": "Registro não encontrado"})

    @app.exception_handler(TenantScopeError)
    async def _escopo(_: Request, exc: TenantScopeError) -> JSONResponse:
        # Erro de programação, não de uso: 500 para aparecer no alerta, não no cliente.
        return JSONResponse(status_code=500, content={"detalhe": f"Falha de escopo: {exc}"})
