from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.db import conexao
from app.core.errors import registrar_handlers
from app.modules.auth.router import router as auth_router
from app.modules.catalogo.router import router as catalogo_router
from app.modules.documentos.router import router as documentos_router
from app.modules.financeiro.router import router as financeiro_router
from app.modules.locais.router import router as locais_router
from app.modules.plataforma.router import router as plataforma_router
from app.modules.vendas.router import router as vendas_router
from app.modules.whitelabel.router import router as whitelabel_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with conexao():
        yield


def criar_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="Gestão+ API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_origin_regex=s.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    registrar_handlers(app)
    app.include_router(auth_router)
    app.include_router(whitelabel_router)
    app.include_router(catalogo_router)
    app.include_router(locais_router)
    app.include_router(vendas_router)
    app.include_router(financeiro_router)
    app.include_router(documentos_router)
    app.include_router(plataforma_router)

    @app.get("/saude", tags=["infra"])
    async def saude() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = criar_app()
