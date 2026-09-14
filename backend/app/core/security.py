"""Hash de senha e emissão/leitura de JWT.

O token carrega o usuário e a empresa ativa. Trocar de empresa = emitir outro token,
nunca aceitar o tenant vindo de header ou body — isso seria a porta de entrada do vazamento.
"""
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_senha(senha: str) -> str:
    return _pwd.hash(senha)


def conferir_senha(senha: str, senha_hash: str) -> bool:
    return _pwd.verify(senha, senha_hash)


def criar_access_token(
    usuario_id: str,
    tenant_id: str | None,
    papel: str | None,
    plataforma_admin: bool = False,
) -> str:
    s = get_settings()
    agora = datetime.now(timezone.utc)
    payload = {
        "sub": usuario_id,
        "tid": tenant_id,
        "papel": papel,
        # Claim proprio: um token de PROPRIETARIO, por mais poderoso que seja dentro da
        # empresa dele, nao abre nenhuma rota de plataforma.
        "plat": plataforma_admin,
        "iat": agora,
        "exp": agora + timedelta(minutes=s.access_token_ttl_minutes),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def ler_access_token(token: str) -> dict:
    s = get_settings()
    return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
