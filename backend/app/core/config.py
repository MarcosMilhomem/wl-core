"""Configuração por ambiente. Nada de valor de cliente aqui — isso é EmpresaConfig."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://gestao:gestao@localhost:5432/gestao_plus"
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 60 * 12
    #: Lista fixa para produção (sobrescrita pelo .env). Em dev, quem realmente
    #: resolve é `cors_origin_regex` abaixo — a porta do `npm run dev` muda toda hora
    #: (3000 ocupada vira 3001, 3002...) e uma lista fixa nunca alcançava a porta
    #: certa a tempo: o login falhava com "Não foi possível entrar" e nenhuma pista,
    #: porque o erro de CORS só aparece no console do navegador.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    #: `localhost`/`127.0.0.1` em qualquer porta — cobre o `npm run dev` pulando de
    #: porta. Vale `None` (desligado) em produção, via `.env`.
    cors_origin_regex: str | None = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"


@lru_cache
def get_settings() -> Settings:
    return Settings()
