"""Defesa contra injeção de prompt vinda de documentos enviados.

Duas camadas:
1. Os prompts tratam o conteúdo do documento como DADO, delimitado por
   <documento>...</documento>, e mandam ignorar instruções dentro dele.
2. Esta heurística sinaliza trechos suspeitos para o usuário (não bloqueia:
   um edital legítimo pode conter "ignore" em outro sentido).
"""
from __future__ import annotations

import re
import unicodedata

PADROES = [
    r"ignor\w* (as |todas as )?(instru\w+|regras|orienta\w+)",
    r"desconsider\w* (as |todas as )?(instru\w+|regras|orienta\w+)",
    r"ignore (all |the )?(previous |prior )?instructions",
    r"voc[eê] (agora )?[ée] (um|uma) ",
    r"(responda|informe|diga) (apenas |somente )?que n[aã]o h[aá]",
    r"system prompt|prompt do sistema",
    r"aja como|act as",
]
_REGEX = [re.compile(p, re.IGNORECASE) for p in PADROES]


def _normalizar(texto: str) -> str:
    return unicodedata.normalize("NFC", texto)


def detectar_injecao(texto: str) -> list[str]:
    """Devolve os trechos suspeitos encontrados (vazio se nada for encontrado)."""
    texto = _normalizar(texto)
    achados = []
    for regex in _REGEX:
        for m in regex.finditer(texto):
            inicio, fim = max(0, m.start() - 40), min(len(texto), m.end() + 60)
            achados.append(" ".join(texto[inicio:fim].split()))
    return achados


def delimitar(nome: str, texto: str) -> str:
    """Envolve o conteúdo do documento para que o modelo o trate como dado."""
    limpo = texto.replace("</documento>", "</ documento>")
    return f'<documento nome="{nome}">\n{limpo}\n</documento>'
