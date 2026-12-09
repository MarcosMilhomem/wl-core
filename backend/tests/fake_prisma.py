"""Prisma de mentira, em memória.

Existe para que os testes de tenancy e das regras de venda rodem sem Postgres e,
principalmente, para que eles falhem quando a camada *esquecer* de filtrar: o fake não
filtra nada sozinho. Se um teste de isolamento passa aqui, passou porque o `TenantDB`
injetou o filtro, não porque o banco foi generoso.

`tx()` faz snapshot e restaura em exceção — é o que torna o teste de rollback
executável sem banco. Não é MVCC: serve para provar a regra "ou tudo, ou nada",
não para provar isolamento entre transações concorrentes. Isso só o Postgres prova,
e está coberto nos testes marcados `integracao`.
"""
from __future__ import annotations

import copy
import pathlib
import re
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

SCHEMA = pathlib.Path(__file__).parents[1] / "prisma" / "schema.prisma"


class _Agora:
    """Sentinela de `now()`."""


AGORA = _Agora()


def _valor_default(bruto: str, tipo: str) -> Any:
    if bruto in ("uuid()", "cuid()"):
        return None  # o id é gerado na criação
    if bruto == "now()":
        # Marcador: resolvido na criação, não no import — senão toda linha nasceria
        # com o mesmo instante e ordenação por data passaria a ser sorte.
        return AGORA
    if bruto in ("true", "false"):
        return bruto == "true"
    if bruto.startswith('"'):
        return bruto.strip('"')
    if tipo.startswith("Decimal"):
        return Decimal(bruto)
    if tipo.startswith("Int"):
        return int(bruto)
    return bruto  # enum: o nome do valor


def _ler_defaults() -> dict[str, dict[str, Any]]:
    """Lê os `@default(...)` e os campos opcionais direto do schema.

    Escrever esta tabela à mão convidaria o fake a divergir do banco em silêncio —
    e um teste que passa contra um fake divergente é pior que teste nenhum.
    """
    texto = SCHEMA.read_text(encoding="utf-8")
    modelos = {m for m in re.findall(r"^model\s+(\w+)", texto, re.MULTILINE)}
    tabela: dict[str, dict[str, Any]] = {}
    for nome, corpo in re.findall(r"^model\s+(\w+)\s*\{(.*?)^\}", texto, re.MULTILINE | re.DOTALL):
        campos: dict[str, Any] = {}
        for linha in corpo.splitlines():
            linha = linha.split("//")[0].strip()
            m = re.match(r"^(\w+)\s+(\w+(?:\?|\[\])?)\s*(.*)$", linha)
            if not m or linha.startswith("@@"):
                continue
            campo, tipo, resto = m.groups()
            nu = tipo.rstrip("?[]")
            if tipo.endswith("[]") or nu in modelos:
                continue  # relação: existe via include, não como coluna
            padrao = re.search(r"@default\((\w+\(\)|[^)]*)\)", resto)
            if padrao:
                valor = _valor_default(padrao.group(1), tipo)
                if valor is not None:
                    campos[campo] = valor
            elif tipo.endswith("?"):
                campos[campo] = None
        tabela[nome.lower()] = campos
    return tabela


DEFAULTS = _ler_defaults()


def _desembrulhar_json(valor: Any) -> Any:
    """Um campo Json é escrito como `prisma.Json(dict)` e lido de volta como dict puro
    — é assim que o Postgres real se comporta (grava jsonb, devolve tipo nativo no
    SELECT). O fake replica esse contrato para que os testes leiam `registro["campo"]`
    como dict, sem se importar com o wrapper de escrita.

    Import tardio e tolerante a falha: `fake_prisma.py` não depende do cliente gerado
    (ver ADR 0002) — sem ele, o valor passa direto, sem desembrulhar.
    """
    try:
        from prisma import Json as PrismaJson
    except ImportError:
        return valor
    return valor.data if isinstance(valor, PrismaJson) else valor

#: Relações que o fake sabe expandir em `include`: modelo -> {campo: (modelo_alvo, fk)}
RELACOES: dict[str, dict[str, tuple[str, str]]] = {
    "pedido": {
        "itens": ("itempedido", "pedidoId"),
        "pagamentos": ("pagamento", "pedidoId"),
    },
    "empresa": {
        "config": ("empresaconfig", "tenantId"),
        "modulos": ("empresamodulo", "tenantId"),
        "usuarios": ("usuarioempresa", "empresaId"),
        "assinatura": ("assinatura", "tenantId"),
    },
    "logplataforma": {
        # "id:<campo>" = relação pelo lado do dono: o próprio registro guarda o id do
        # alvo em <campo>, ao contrário das outras entradas (o alvo guarda a fk daqui).
        "autor": ("usuario", "id:autorId"),
        "empresa": ("empresa", "id:tenantId"),
    },
    "usuarioempresa": {
        "empresa": ("empresa", "id:empresaId"),
        "usuario": ("usuario", "id:usuarioId"),
    },
}

#: Relações que devolvem um objeto, não uma lista.
RELACOES_UM: dict[str, set[str]] = {
    "empresa": {"config", "assinatura"},
    "logplataforma": {"autor", "empresa"},
    "usuarioempresa": {"empresa", "usuario"},
}


class _Registro(dict):
    def __getattr__(self, nome: str) -> Any:
        try:
            return self[nome]
        except KeyError as e:
            raise AttributeError(nome) from e


def _valor_casa(valor: Any, criterio: Any) -> bool:
    """Suporta os operadores que os módulos realmente usam.

    Um operador desconhecido levanta em vez de ignorar: silenciar aqui faria o fake
    devolver linhas demais e o teste passar por engano.
    """
    if not isinstance(criterio, dict):
        return valor == criterio

    conhecidos = {"in", "contains", "mode", "not", "gte", "lte", "gt", "lt"}
    if desconhecidos := set(criterio) - conhecidos:
        raise NotImplementedError(f"operador não suportado pelo fake: {desconhecidos}")

    # Vários operadores podem vir juntos: {"gte": x, "lte": y}, {"lte": x, "not": None}.
    if "in" in criterio and valor not in criterio["in"]:
        return False
    if "contains" in criterio:
        alvo, busca = str(valor), str(criterio["contains"])
        if criterio.get("mode") == "insensitive":
            alvo, busca = alvo.lower(), busca.lower()
        if busca not in alvo:
            return False
    if "not" in criterio and valor == criterio["not"]:
        return False
    for op, comparar in (
        ("gte", lambda a, b: a >= b),
        ("lte", lambda a, b: a <= b),
        ("gt", lambda a, b: a > b),
        ("lt", lambda a, b: a < b),
    ):
        if op in criterio:
            # None nunca satisfaz comparação de ordem — como no SQL.
            if valor is None or not comparar(valor, criterio[op]):
                return False
    return True


def _casa(reg: dict, where: dict | None) -> bool:
    return all(_valor_casa(reg.get(k), v) for k, v in (where or {}).items())


class FakeDelegate:
    def __init__(self, nome: str, dono: "FakePrisma") -> None:
        self.nome = nome
        self._dono = dono
        self.linhas: list[_Registro] = []

    # -- leitura ------------------------------------------------------------
    def _expandir(self, reg: _Registro, include: dict | None) -> _Registro:
        if not include:
            return reg
        saida = _Registro(reg)
        for campo, ligado in include.items():
            if not ligado:
                continue
            alvo, fk = RELACOES[self.nome][campo]
            if fk.startswith("id:"):
                # Relação pelo lado do dono: este registro guarda o id do alvo.
                chave = fk.removeprefix("id:")
                ligados = [r for r in self._dono.delegate(alvo).linhas if r.get("id") == reg.get(chave)]
            else:
                ligados = [r for r in self._dono.delegate(alvo).linhas if r.get(fk) == reg["id"]]
            if campo in RELACOES_UM.get(self.nome, set()):
                saida[campo] = ligados[0] if ligados else None
            else:
                saida[campo] = ligados
        return saida

    def _ordenar(self, linhas: list[_Registro], order: dict | None) -> list[_Registro]:
        if not order:
            return linhas
        (campo, direcao), = order.items()
        return sorted(linhas, key=lambda r: r.get(campo), reverse=(direcao == "desc"))

    async def find_many(self, where=None, order=None, take=None, include=None, **kw):
        linhas = self._ordenar([r for r in self.linhas if _casa(r, where)], order)
        if take is not None:
            linhas = linhas[:take]
        return [self._expandir(r, include) for r in linhas]

    async def find_first(self, where=None, order=None, include=None, **kw):
        linhas = await self.find_many(where=where, order=order, take=1, include=include)
        return linhas[0] if linhas else None

    async def find_unique(self, where=None, include=None, **kw):
        # Fiel ao Prisma real: busca por chave única, sem nenhuma noção de tenant.
        reg = next((r for r in self.linhas if _casa(r, where)), None)
        return self._expandir(reg, include) if reg is not None else None

    async def count(self, where=None, **kw) -> int:
        return len([r for r in self.linhas if _casa(r, where)])

    # -- escrita ------------------------------------------------------------
    async def create(self, data, include=None, **kw) -> _Registro:
        # Os defaults vêm do schema, como viriam do Postgres.
        bruto = {"id": str(uuid.uuid4()), **DEFAULTS.get(self.nome, {}), **data}
        agora = datetime.now(timezone.utc)
        reg = _Registro(
            {
                k: (agora if isinstance(v, _Agora) else _desembrulhar_json(v))
                for k, v in bruto.items()
            }
        )
        self.linhas.append(reg)
        return self._expandir(reg, include)

    async def create_many(self, data, **kw) -> int:
        for item in data:
            await self.create(item)
        return len(data)

    async def update(self, where, data, **kw) -> _Registro | None:
        alvo = next((r for r in self.linhas if _casa(r, where)), None)
        if alvo is not None:
            alvo.update({k: _desembrulhar_json(v) for k, v in data.items()})
        return alvo

    async def update_many(self, where, data, **kw) -> int:
        alvos = [r for r in self.linhas if _casa(r, where)]
        dados = {k: _desembrulhar_json(v) for k, v in data.items()}
        for r in alvos:
            r.update(dados)
        return len(alvos)

    async def delete(self, where, **kw) -> _Registro | None:
        alvo = next((r for r in self.linhas if _casa(r, where)), None)
        if alvo is not None:
            self.linhas.remove(alvo)
        return alvo

    async def delete_many(self, where=None, **kw) -> int:
        alvos = [r for r in self.linhas if _casa(r, where)]
        for r in alvos:
            self.linhas.remove(r)
        return len(alvos)

    async def upsert(self, where, data, **kw) -> _Registro:
        alvo = await self.find_unique(where=where)
        if alvo is None:
            return await self.create(data["create"])
        alvo.update(data["update"])
        return alvo


MODELOS = (
    "empresa",
    "usuario",
    "usuarioempresa",
    "empresaconfig",
    "empresamodulo",
    "cliente",
    "produto",
    "servico",
    "pedido",
    "itempedido",
    "pagamento",
    "movimentoestoque",
    "localestoque",
    "saldolocal",
    "categoria",
    "lancamentofinanceiro",
    "documento",
    "plano",
    "assinatura",
    "cobranca",
    "logplataforma",
)


class FakePrisma:
    def __init__(self) -> None:
        self._delegates = {nome: FakeDelegate(nome, self) for nome in MODELOS}
        for nome, d in self._delegates.items():
            setattr(self, nome, d)

    def delegate(self, nome: str) -> FakeDelegate:
        return self._delegates[nome]

    def _snapshot(self) -> dict[str, list[_Registro]]:
        return {nome: copy.deepcopy(d.linhas) for nome, d in self._delegates.items()}

    def _restaurar(self, snap: dict[str, list[_Registro]]) -> None:
        for nome, linhas in snap.items():
            self._delegates[nome].linhas = linhas

    @asynccontextmanager
    async def tx(self):
        """Ou tudo, ou nada: qualquer exceção desfaz o que a transação escreveu."""
        snap = self._snapshot()
        try:
            yield self
        except BaseException:
            self._restaurar(snap)
            raise
