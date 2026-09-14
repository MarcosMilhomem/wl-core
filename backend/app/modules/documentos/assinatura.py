"""Assinatura simples: hash do conteúdo + carimbo vinculado à conta verificada.

Não é ICP-Brasil — isso está fora da base, por decisão de produto. O que isto garante:
se alguém alterar o conteúdo do documento depois de assinado, a verificação acusa.
Quem assinou e quando ficam presos ao mesmo hash, então também não dá para trocar o
autor sem invalidar a assinatura.

O que isto *não* garante: validade jurídica perante terceiros que não confiam neste
sistema. Um recibo assinado aqui prova integridade interna, não é documento com fé
pública.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

VERSAO = "gestao-plus-sig-v1"


def precisao_de_persistencia(momento: datetime) -> datetime:
    """Arredonda para a precisão que o Postgres realmente grava (`timestamp(3)`,
    milissegundos — o `DateTime` padrão do Prisma).

    O hash tem de ser calculado sobre o valor que sai do banco na verificação, não sobre
    o valor em memória no instante da assinatura: `datetime.now()` tem microssegundos,
    e sem este arredondamento a verificação falharia sempre — mesmo sem nenhuma
    adulteração — porque a escrita já teria truncado a precisão antes da leitura.

    Postgres arredonda para o milissegundo mais próximo (não trunca), por isso a soma
    em `timedelta` em vez de um corte seco: mantém o "carry" correto quando os
    microssegundos passam de 999500 e viram o segundo seguinte.
    """
    micros_arredondados = round(momento.microsecond / 1000) * 1000
    base = momento.replace(microsecond=0)
    return base + timedelta(microseconds=micros_arredondados)


def _canonico(valor: Any) -> str:
    """Serialização estável: mesma entrada, mesmo texto, sempre.

    `sort_keys` é o que importa — sem ele, a ordem das chaves de um dict mudaria o hash
    e um documento intocado passaria a falhar na verificação.
    """
    return json.dumps(valor, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def calcular_hash(
    *,
    tenant_id: str,
    tipo: str,
    numero: int,
    titulo: str,
    conteudo: dict,
    assinado_por: str,
    assinado_em: datetime,
) -> str:
    """Hash de tudo que define o documento, incluindo quem assinou e quando.

    Todos os campos entram: mudar o número, o título, o corpo, o autor ou o instante
    produz outro hash. É isso que torna a assinatura verificável depois.
    """
    material = _canonico(
        {
            "v": VERSAO,
            "tenant": tenant_id,
            "tipo": tipo,
            "numero": numero,
            "titulo": titulo,
            "conteudo": conteudo,
            "por": assinado_por,
            "em": assinado_em.isoformat(),
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Verificacao:
    valida: bool
    motivo: str
    hash_esperado: str | None = None
    hash_registrado: str | None = None


def verificar(documento, hash_registrado: str | None) -> Verificacao:
    """Recalcula o hash a partir do estado atual e compara com o que ficou gravado."""
    if not hash_registrado:
        return Verificacao(False, "Documento não assinado")
    if not documento.assinadoPor or not documento.assinadoEm:
        return Verificacao(False, "Assinatura sem autor ou sem data")

    esperado = calcular_hash(
        tenant_id=documento.tenantId,
        tipo=documento.tipo,
        numero=documento.numero,
        titulo=documento.titulo,
        conteudo=documento.conteudo,
        assinado_por=documento.assinadoPor,
        assinado_em=documento.assinadoEm,
    )
    if esperado != hash_registrado:
        return Verificacao(
            False,
            "Conteúdo alterado depois da assinatura",
            hash_esperado=esperado,
            hash_registrado=hash_registrado,
        )
    return Verificacao(True, "Assinatura íntegra", esperado, hash_registrado)


def codigo_curto(hash_completo: str) -> str:
    """Os doze primeiros dígitos, em grupos de quatro — o que vai impresso no rodapé.

    Serve para conferência a olho contra a tela de verificação. Não substitui o hash
    completo, que é o que a verificação usa.
    """
    inicio = hash_completo[:12].upper()
    return "-".join(inicio[i : i + 4] for i in range(0, 12, 4))
