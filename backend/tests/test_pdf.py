"""Renderização em PDF.

Pula quando o WeasyPrint não consegue carregar as bibliotecas de sistema (no Windows,
o GTK). Pular não é passar: o HTML fica coberto pelos testes de template, mas a
conversão em si só é verificada onde o WeasyPrint funciona.
"""
from datetime import datetime, timezone

import pytest

from app.modules.documentos.pdf import PdfIndisponivel, disponivel, html_para_pdf
from app.modules.documentos.template import Marca, renderizar_html

sem_weasyprint = pytest.mark.skipif(
    not disponivel(),
    reason="WeasyPrint sem as bibliotecas de sistema (instale o GTK no Windows)",
)


def _html(accent: str, nome: str) -> str:
    return renderizar_html(
        tipo="ORCAMENTO",
        numero=1,
        titulo="Festa",
        conteudo={
            "cliente": {"nome": "Maria"},
            "itens": [
                {"nome": "Espetinho", "quantidade": "50",
                 "preco_unitario": "12.00", "subtotal": "600.00"}
            ],
            "total": "600.00",
        },
        marca=Marca(nome_exibicao=nome, accent=accent, on_accent="#ffffff"),
        criado_em=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )


@sem_weasyprint
def test_gera_pdf_valido():
    pdf = html_para_pdf(_html("#b4372c", "Espetaria do Zé"))
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 1000


@sem_weasyprint
def test_dois_pdfs_de_empresas_diferentes_saem_diferentes():
    """O critério do plano, agora em bytes: mesmo template, marcas diferentes."""
    a = html_para_pdf(_html("#b4372c", "Espetaria do Zé"))
    b = html_para_pdf(_html("#0b7077", "Oficina Central"))
    assert a != b


def test_ausencia_do_weasyprint_da_erro_explicativo():
    """Quando falta a biblioteca, o erro precisa dizer o que instalar."""
    if disponivel():
        pytest.skip("WeasyPrint disponível neste ambiente")
    with pytest.raises(PdfIndisponivel, match="GTK"):
        html_para_pdf("<p>x</p>")
