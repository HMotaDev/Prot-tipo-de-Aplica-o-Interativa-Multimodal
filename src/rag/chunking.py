"""Divisão em trechos (chunks).

- Base legal: um trecho por artigo (seções '## Art. N'), porque a pergunta
  típica é "o que diz o art. X" e o artigo é a unidade de citação.
- Documentos do processo: blocos de ~900 caracteres por parágrafos, com
  sobreposição de 1 parágrafo, para não cortar cláusulas no meio.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Trecho:
    id: str
    fonte: str  # arquivo de origem
    titulo: str  # ex.: "Lei 14.133/2021, art. 28" ou "TR, parte 2"
    texto: str


def por_artigos(caminho: Path) -> list[Trecho]:
    conteudo = caminho.read_text(encoding="utf-8")
    partes = re.split(r"^## ", conteudo, flags=re.MULTILINE)
    trechos = []
    for parte in partes[1:]:
        titulo, _, corpo = parte.partition("\n")
        titulo = titulo.strip()
        trechos.append(Trecho(id=f"{caminho.stem}:{titulo}", fonte=caminho.name,
                              titulo=titulo, texto=f"{titulo}\n{corpo.strip()}"))
    return trechos


def por_paragrafos(fonte: str, texto: str, tamanho: int = 900) -> list[Trecho]:
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\d+(?:\.\d+)*[.)]? )", texto) if p and p.strip()]
    trechos, atual = [], []
    for p in paragrafos:
        if atual and sum(len(x) for x in atual) + len(p) > tamanho:
            trechos.append(atual)
            atual = atual[-1:]  # sobreposição de um parágrafo
        atual.append(p)
    if atual:
        trechos.append(atual)
    return [Trecho(id=f"{fonte}:{i + 1}", fonte=fonte, titulo=f"{fonte}, parte {i + 1}", texto="\n".join(t))
            for i, t in enumerate(trechos)]
