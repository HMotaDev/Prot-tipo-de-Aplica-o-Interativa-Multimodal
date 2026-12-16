"""Gera docs/relatorio.pdf a partir de docs/relatorio.md (sem pandoc).

Markdown -> HTML (biblioteca `markdown`) -> PDF pelo Chrome ou Edge em modo headless.
O diagrama Mermaid é desenhado no navegador (mermaid.js via CDN, precisa de internet).

    pip install markdown
    python docs/gerar_pdf.py                 # usa os prints de docs/prints/
    python docs/gerar_pdf.py --rascunho      # troca prints ausentes por caixas cinza
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent
NAVEGADORES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "chromium-browser", "msedge",
]

CSS = """
@page { size: A4; margin: 1.6cm 1.7cm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10pt; line-height: 1.38; color: #1a1a1a; }
h1 { font-size: 16pt; margin: 0 0 6pt; color: #12355b; }
h2 { font-size: 12.5pt; margin: 13pt 0 4pt; color: #12355b; border-bottom: 1px solid #c9d3df; padding-bottom: 2pt; }
h3 { font-size: 11pt; margin: 9pt 0 3pt; color: #12355b; }
p, li { margin: 3pt 0; text-align: justify; }
ul, ol { margin: 3pt 0; padding-left: 18pt; }
table { border-collapse: collapse; margin: 5pt 0; font-size: 8.8pt; width: 100%; page-break-inside: avoid; }
th, td { border: 1px solid #b8c2cc; padding: 2.5pt 5pt; text-align: left; }
th { background: #e8eef5; }
code { font-family: Consolas, monospace; font-size: 8.8pt; background: #f2f4f7; padding: 0 2pt; }
img { border: 1px solid #b8c2cc; margin-top: 5pt; page-break-inside: avoid; vertical-align: top; }
em { color: #444; }
p:has(> em:only-child) { font-size: 8.8pt; margin-bottom: 8pt; }
.mermaid { text-align: center; margin: 4pt 0; page-break-inside: avoid; }
.mermaid svg { max-height: 11cm; width: auto; }
.rascunho { display: inline-block; background: #e5e7eb; border: 1px dashed #888; aspect-ratio: 16/8;
            text-align: center; color: #555; font-size: 9pt; padding-top: 60pt; box-sizing: border-box; }
"""


def converter(md: str, rascunho: bool) -> str:
    # Bloco mermaid vira <div class="mermaid"> antes da conversão.
    md = re.sub(r"```mermaid\n(.*?)```", lambda m: f'<div class="mermaid">\n{m.group(1)}</div>', md, flags=re.S)
    if rascunho:
        def troca(m):
            caminho, largura = m.group(1), m.group(2)
            if (DOCS / caminho).exists():
                return m.group(0)
            return f'<span class="rascunho" style="width:{largura}">print pendente:<br>{caminho}</span>'
        md = re.sub(r'<img src="([^"]+)" width="([^"]+)">', troca, md)
    corpo = markdown.markdown(md, extensions=["tables", "md_in_html"])
    base = DOCS.as_uri() + "/"
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><base href="{base}">
<title>Relatório</title><style>{CSS}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad: true, theme: "neutral", flowchart: {{useMaxWidth: true}}}});</script>
</head><body>{corpo}</body></html>"""


def navegador() -> str:
    for n in NAVEGADORES:
        if Path(n).exists() or shutil.which(n):
            return n
    raise SystemExit("Chrome ou Edge não encontrado.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rascunho", action="store_true")
    ap.add_argument("--saida", default=str(DOCS / "relatorio.pdf"))
    args = ap.parse_args()

    html = converter((DOCS / "relatorio.md").read_text(encoding="utf-8"), args.rascunho)
    with tempfile.TemporaryDirectory() as tmp:
        arq = Path(tmp) / "relatorio.html"
        arq.write_text(html, encoding="utf-8")
        subprocess.run([navegador(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--allow-file-access-from-files", "--virtual-time-budget=20000",
                        f"--print-to-pdf={args.saida}", arq.as_uri()], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("PDF gerado em", args.saida)


if __name__ == "__main__":
    main()
