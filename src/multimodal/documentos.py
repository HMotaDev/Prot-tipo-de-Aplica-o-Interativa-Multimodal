"""Leitura e validação de PDFs e imagens antes de qualquer chamada paga.

Arquivos inválidos são barrados aqui, com mensagem clara, sem gastar tokens.
PDFs com camada de texto têm o texto extraído localmente (PyMuPDF) para o RAG;
PDFs escaneados e imagens são transcritos pelo próprio Gemini (multimodal).
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image, UnidentifiedImageError

from src import config
from src.llm.erros import ErroAplicacao

MIN_CARACTERES_POR_PAGINA = 80  # abaixo disso, consideramos o PDF escaneado


@dataclass
class Documento:
    nome: str
    mime: str
    dados: bytes
    paginas: int = 1
    texto: str = ""  # texto por PyMuPDF ou transcrição do Gemini

    @property
    def precisa_transcricao(self) -> bool:
        return len(self.texto.strip()) < MIN_CARACTERES_POR_PAGINA * self.paginas

    @property
    def eh_imagem(self) -> bool:
        return self.mime.startswith("image/")


def carregar(nome: str, dados: bytes) -> Documento:
    extensao = Path(nome).suffix.lower()
    mime = config.TIPOS_ACEITOS.get(extensao)
    if mime is None:
        aceitos = ", ".join(sorted(config.TIPOS_ACEITOS))
        raise ErroAplicacao("tipo_nao_suportado", f"O arquivo “{nome}” não é de um tipo suportado.",
                            f"Envie arquivos {aceitos}.")
    if not dados:
        raise ErroAplicacao("arquivo_vazio", f"O arquivo “{nome}” está vazio.")
    if len(dados) > config.TAMANHO_MAXIMO_MB * 1024 * 1024:
        raise ErroAplicacao("arquivo_grande", f"O arquivo “{nome}” passa de {config.TAMANHO_MAXIMO_MB} MB.",
                            "Divida o documento ou reduza a resolução das imagens.")
    if mime == "application/pdf":
        return _carregar_pdf(nome, dados)
    return _carregar_imagem(nome, mime, dados)


def _carregar_pdf(nome: str, dados: bytes) -> Documento:
    try:
        pdf = pymupdf.open(stream=dados, filetype="pdf")
    except Exception as e:  # noqa: BLE001
        raise ErroAplicacao("arquivo_ilegivel", f"Não foi possível abrir “{nome}” como PDF.",
                            "O arquivo pode estar corrompido ou não ser um PDF de verdade.") from e
    if pdf.needs_pass:
        raise ErroAplicacao("pdf_protegido", f"O PDF “{nome}” está protegido por senha.",
                            "Remova a senha antes de enviar.")
    if pdf.page_count == 0:
        raise ErroAplicacao("arquivo_ilegivel", f"O PDF “{nome}” não tem páginas.")
    if pdf.page_count > config.PAGINAS_MAXIMAS:
        raise ErroAplicacao("pdf_longo", f"O PDF “{nome}” tem {pdf.page_count} páginas (máximo {config.PAGINAS_MAXIMAS}).",
                            "Envie apenas as seções relevantes do documento.")
    texto = "\n".join(p.get_text() for p in pdf)
    return Documento(nome=nome, mime="application/pdf", dados=dados, paginas=pdf.page_count, texto=texto)


def _carregar_imagem(nome: str, mime: str, dados: bytes) -> Documento:
    try:
        with Image.open(io.BytesIO(dados)) as img:
            img.verify()
        with Image.open(io.BytesIO(dados)) as img:
            largura, altura = img.size
    except (UnidentifiedImageError, OSError) as e:
        raise ErroAplicacao("arquivo_ilegivel", f"Não foi possível abrir “{nome}” como imagem.",
                            "O arquivo pode estar corrompido.") from e
    if min(largura, altura) < 300:
        raise ErroAplicacao("imagem_pequena", f"A imagem “{nome}” tem resolução muito baixa ({largura}×{altura}).",
                            "Fotografe ou digitalize o documento com pelo menos 300 px no menor lado.")
    return Documento(nome=nome, mime=mime, dados=dados, paginas=1)
