"""HTML para PDF via WeasyPrint.

Isolado num módulo próprio porque o WeasyPrint depende de bibliotecas de sistema
(Pango/Cairo/GDK-PixBuf — no Windows, o pacote GTK). Importar no topo do serviço faria
o app inteiro deixar de subir num ambiente sem GTK, inclusive as rotas que não geram PDF.

Aqui o import é tardio e a ausência vira erro claro na hora de gerar, não na hora de subir.
"""
from __future__ import annotations

from functools import lru_cache


class PdfIndisponivel(RuntimeError):
    """WeasyPrint não conseguiu carregar as bibliotecas de sistema."""


@lru_cache(maxsize=1)
def disponivel() -> bool:
    """Se dá para gerar PDF nesta máquina. Cacheado: o import é caro."""
    try:
        import weasyprint  # noqa: F401
    except Exception:
        return False
    return True


def html_para_pdf(html: str, base_url: str | None = None) -> bytes:
    """Renderiza. `base_url` permite que a logo seja referenciada por caminho relativo."""
    try:
        from weasyprint import HTML
    except Exception as erro:  # pragma: no cover — depende do ambiente
        raise PdfIndisponivel(
            "WeasyPrint não carregou. No Windows, instale o GTK "
            "(https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer); "
            "no Debian/Ubuntu, libpango-1.0-0 libpangoft2-1.0-0 libcairo2. "
            "O HTML do documento continua disponível em /documentos/{id}/html."
        ) from erro
    return HTML(string=html, base_url=base_url).write_pdf()
