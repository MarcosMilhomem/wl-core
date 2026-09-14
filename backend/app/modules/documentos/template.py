"""Renderização do documento em HTML.

Um template só para orçamento, recibo e OS — o que muda entre eles é o rótulo, a
presença de validade e o texto de fecho, não a estrutura. Três templates separados
seriam três lugares para corrigir o mesmo bug de layout.

A marca (`--brand-accent`, logo, nome de exibição) entra aqui, vinda de `EmpresaConfig`.
Os demais valores são os tokens fixos do design system: um documento de cliente diferente
muda de cor e de logo, nunca de tipografia ou de espaçamento.

Separado da geração de PDF de propósito: o HTML é onde a marca é aplicada, e ele pode
ser testado em qualquer máquina. O WeasyPrint exige bibliotecas de sistema (GTK) que nem
todo ambiente de desenvolvimento tem.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from html import escape

# Tokens fixos, copiados de web/app/tokens.css. O PDF não carrega o CSS do web, então
# os valores precisam existir aqui — mas continuam sendo os mesmos tokens, não hex solto.
TOKENS = {
    "surface": "#ffffff",
    "border": "#e3e5ea",
    "divider": "#eef0f3",
    "text-strong": "#16181d",
    "text": "#3d424e",
    "text-muted": "#767d8c",
    "text-faint": "#9ba2af",
    "success": "#1f7a4d",
    "font-ui": "'Instrument Sans', 'Helvetica Neue', Arial, sans-serif",
    "font-mono": "'IBM Plex Mono', 'SFMono-Regular', Consolas, monospace",
}

ROTULOS = {
    "ORCAMENTO": "Orçamento",
    "RECIBO": "Recibo",
    "ORDEM_SERVICO": "Ordem de serviço",
}

FECHOS = {
    "ORCAMENTO": "Este orçamento é válido até {validade}.",
    "RECIBO": "Recebemos a importância acima descrita.",
    "ORDEM_SERVICO": "Serviço registrado conforme descrito acima.",
}


@dataclass(frozen=True)
class Marca:
    """Os quatro valores que mudam por empresa — nada mais entra aqui."""

    nome_exibicao: str
    accent: str
    on_accent: str
    logo_url: str | None = None


def brl(valor) -> str:
    """`R$ 1.240,00` — sempre com separador de milhar, como manda o design system."""
    v = Decimal(str(valor)).quantize(Decimal("0.01"))
    inteiro, centavos = f"{v:.2f}".split(".")
    negativo = inteiro.startswith("-")
    inteiro = inteiro.lstrip("-")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    return f"{'-' if negativo else ''}R$ {'.'.join(grupos)},{centavos}"


def _data_br(valor) -> str:
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    if isinstance(valor, datetime):
        valor = valor.date()
    return valor.strftime("%d/%m/%Y") if isinstance(valor, date) else ""


def _iniciais(nome: str) -> str:
    partes = [p for p in nome.split() if p]
    if not partes:
        return "?"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[-1][0]).upper()


def _marca_svg(marca: Marca) -> str:
    """Logo quando existe; iniciais quando não. Um documento nunca sai sem marca."""
    if marca.logo_url:
        return (
            f'<img class="marca" src="{escape(marca.logo_url, quote=True)}" '
            f'alt="{escape(marca.nome_exibicao, quote=True)}">'
        )
    return f'<div class="marca iniciais">{escape(_iniciais(marca.nome_exibicao))}</div>'


def _linhas_itens(itens: list[dict]) -> str:
    if not itens:
        return '<tr><td colspan="4" class="vazio">Sem itens</td></tr>'
    linhas = []
    for item in itens:
        quantidade = Decimal(str(item.get("quantidade", 1)))
        # Quantidade inteira sai sem casas; 0,350 kg mantém as três.
        qtd_txt = f"{quantidade.normalize():f}" if quantidade % 1 else f"{int(quantidade)}"
        linhas.append(
            "<tr>"
            f'<td class="desc">{escape(str(item.get("nome", "")))}</td>'
            f'<td class="num">{qtd_txt}</td>'
            f'<td class="num">{brl(item.get("preco_unitario", 0))}</td>'
            f'<td class="num total">{brl(item.get("subtotal", 0))}</td>'
            "</tr>"
        )
    return "".join(linhas)


def _estilo(marca: Marca) -> str:
    t = TOKENS
    return f"""
@page {{ size: A4; margin: 14mm 14mm 18mm; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; font-family: {t["font-ui"]}; font-size: 11px;
  color: {t["text"]}; background: {t["surface"]};
}}
.cabecalho {{
  display: flex; align-items: center; gap: 12px;
  background: {marca.accent}; color: {marca.on_accent};
  padding: 16px 18px; border-radius: 12px;
}}
.marca {{
  width: 32px; height: 32px; border-radius: 9px; object-fit: contain;
  background: rgba(255,255,255,0.24); flex-shrink: 0;
}}
.marca.iniciais {{
  display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 700; color: {marca.on_accent};
}}
.empresa {{ font-size: 15px; font-weight: 600; letter-spacing: -0.01em; }}
.tipo {{
  margin-left: auto; text-align: right;
  font-family: {t["font-mono"]}; font-size: 10px; font-weight: 600;
  letter-spacing: 0.06em; text-transform: uppercase; opacity: 0.85;
}}
.tipo .numero {{ display: block; font-size: 20px; letter-spacing: -0.01em; opacity: 1; }}
.bloco {{ margin-top: 18px; }}
.rotulo {{
  font-family: {t["font-mono"]}; font-size: 10px; font-weight: 600;
  letter-spacing: 0.06em; text-transform: uppercase; color: {t["text-muted"]};
  margin-bottom: 6px;
}}
.destinatario {{ font-size: 13px; font-weight: 600; color: {t["text-strong"]}; }}
.detalhe {{ font-size: 11px; color: {t["text-muted"]}; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 6px; }}
th {{
  text-align: left; font-family: {t["font-mono"]}; font-size: 10px; font-weight: 600;
  letter-spacing: 0.06em; text-transform: uppercase; color: {t["text-muted"]};
  padding: 8px 0; border-bottom: 1px solid {t["border"]};
}}
td {{ padding: 10px 0; border-bottom: 1px solid {t["divider"]}; vertical-align: top; }}
td.desc {{ font-size: 12px; color: {t["text-strong"]}; }}
td.num, th.num {{ text-align: right; font-family: {t["font-mono"]}; }}
td.total {{ font-weight: 600; color: {t["text-strong"]}; }}
td.vazio {{ text-align: center; color: {t["text-faint"]}; padding: 18px 0; }}
.totais {{ margin-top: 14px; margin-left: auto; width: 58%; }}
.totais .linha {{ display: flex; justify-content: space-between; padding: 5px 0; }}
.totais .grande {{
  border-top: 1px solid {t["border"]}; margin-top: 4px; padding-top: 10px;
  font-size: 15px; font-weight: 700; color: {t["text-strong"]};
}}
.totais .valor {{ font-family: {t["font-mono"]}; font-weight: 600; }}
.observacao {{
  margin-top: 16px; padding: 12px 14px; border: 1px solid {t["border"]};
  border-radius: 12px; font-size: 11px; color: {t["text"]};
}}
.fecho {{ margin-top: 18px; font-size: 11px; color: {t["text-muted"]}; }}
.assinatura {{
  margin-top: 22px; padding: 14px 16px;
  border: 1px solid {t["border"]}; border-radius: 12px;
}}
.assinatura .quem {{ font-size: 12px; font-weight: 600; color: {t["text-strong"]}; }}
.assinatura .selo {{
  display: inline-block; margin-top: 6px; padding: 4px 7px; border-radius: 4px;
  font-family: {t["font-mono"]}; font-size: 9px; font-weight: 600;
  color: {t["success"]}; background: #e6f2eb;
}}
.assinatura .codigo {{
  margin-top: 8px; font-family: {t["font-mono"]}; font-size: 10px;
  color: {t["text-muted"]}; word-break: break-all;
}}
.sem-assinatura {{
  margin-top: 22px; padding: 14px 16px; border: 1px dashed {t["text-faint"]};
  border-radius: 12px; font-size: 11px; color: {t["text-muted"]};
}}
.rodape {{
  margin-top: 20px; padding-top: 10px; border-top: 1px solid {t["divider"]};
  font-size: 10px; color: {t["text-faint"]}; display: flex; justify-content: space-between;
}}
""".strip()


def renderizar_html(
    *,
    tipo: str,
    numero: int,
    titulo: str,
    conteudo: dict,
    marca: Marca,
    criado_em: datetime,
    valido_ate: date | datetime | None = None,
    assinatura: dict | None = None,
) -> str:
    """HTML completo do documento, pronto para virar PDF ou ser aberto no navegador."""
    rotulo = ROTULOS.get(tipo, tipo)
    itens = conteudo.get("itens", [])
    subtotal = sum(Decimal(str(i.get("subtotal", 0))) for i in itens)
    desconto = Decimal(str(conteudo.get("desconto", 0)))
    total = Decimal(str(conteudo.get("total", subtotal - desconto)))

    destinatario = conteudo.get("cliente") or {}
    detalhes = " · ".join(
        p for p in (destinatario.get("documento"), destinatario.get("telefone")) if p
    )

    if assinatura:
        selo = (
            f'<div class="assinatura">'
            f'<div class="rotulo">Assinado digitalmente</div>'
            f'<div class="quem">{escape(assinatura["nome"])}</div>'
            f'<div class="detalhe">{escape(assinatura.get("email", ""))} · '
            f'{_data_br(assinatura["em"])} às {assinatura["em"].strftime("%H:%M")}</div>'
            f'<div class="selo">CONTA VERIFICADA · {escape(assinatura["codigo"])}</div>'
            f'<div class="codigo">{escape(assinatura["hash"])}</div>'
            f"</div>"
        )
    else:
        selo = '<div class="sem-assinatura">Documento ainda não assinado.</div>'

    fecho = FECHOS.get(tipo, "")
    if "{validade}" in fecho:
        fecho = fecho.format(validade=_data_br(valido_ate) if valido_ate else "—")

    observacao = conteudo.get("observacao")
    bloco_observacao = (
        f'<div class="observacao"><div class="rotulo">Observações</div>'
        f"{escape(str(observacao))}</div>"
        if observacao
        else ""
    )

    linha_desconto = (
        f'<div class="linha"><span>Desconto</span>'
        f'<span class="valor">- {brl(desconto)}</span></div>'
        if desconto
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>{escape(rotulo)} {numero} — {escape(marca.nome_exibicao)}</title>
<style>{_estilo(marca)}</style></head>
<body>
  <div class="cabecalho">
    {_marca_svg(marca)}
    <div class="empresa">{escape(marca.nome_exibicao)}</div>
    <div class="tipo">{escape(rotulo)}<span class="numero">Nº {numero}</span></div>
  </div>

  <div class="bloco">
    <div class="rotulo">Destinatário</div>
    <div class="destinatario">{escape(destinatario.get("nome", "Consumidor"))}</div>
    {f'<div class="detalhe">{escape(detalhes)}</div>' if detalhes else ""}
  </div>

  <div class="bloco">
    <div class="rotulo">{escape(titulo)}</div>
    <table>
      <thead><tr>
        <th>Item</th><th class="num">Qtd</th><th class="num">Unitário</th><th class="num">Total</th>
      </tr></thead>
      <tbody>{_linhas_itens(itens)}</tbody>
    </table>
  </div>

  <div class="totais">
    <div class="linha"><span>Subtotal</span><span class="valor">{brl(subtotal)}</span></div>
    {linha_desconto}
    <div class="linha grande"><span>Total</span><span class="valor">{brl(total)}</span></div>
  </div>

  {bloco_observacao}
  <div class="fecho">{escape(fecho)}</div>
  {selo}

  <div class="rodape">
    <span>{escape(marca.nome_exibicao)}</span>
    <span>Emitido em {_data_br(criado_em)}</span>
  </div>
</body></html>"""
