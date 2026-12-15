"""Análise cruzada entre ETP, TR e Edital — feita em Python, não pelo LLM.

Decisão de projeto: o LLM extrai os campos; a comparação é determinística.
Assim a lista de inconsistências não alucina e é reproduzível nos testes.
"""
from __future__ import annotations

import re
import unicodedata
from itertools import combinations

from src.schemas import ExtracaoDocumento, Inconsistencia

TOLERANCIA_VALOR = 0.01  # 1% de diferença no valor estimado


def brl(valor: float) -> str:
    """Formata no padrão brasileiro: R$ 1.234,56."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _norm(texto: str | None) -> str:
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", t).strip()


def _palavras(texto: str | None) -> set[str]:
    return {p for p in _norm(texto).split() if len(p) > 3}


def _mesmo_item(a: str, b: str) -> bool:
    pa, pb = _palavras(a), _palavras(b)
    if not pa or not pb:
        return False
    return len(pa & pb) / min(len(pa), len(pb)) >= 0.5


def comparar(extracoes: dict[str, ExtracaoDocumento]) -> list[Inconsistencia]:
    """Compara todos os pares de documentos. Chave do dicionário = nome do arquivo."""
    achados: list[Inconsistencia] = []
    for (na, a), (nb, b) in combinations(extracoes.items(), 2):
        docs = [f"{na} ({a.tipo_documento})", f"{nb} ({b.tipo_documento})"]

        for ia in a.quantitativos:
            for ib in b.quantitativos:
                if (_mesmo_item(ia.descricao, ib.descricao) and ia.quantidade is not None
                        and ib.quantidade is not None and ia.quantidade != ib.quantidade):
                    achados.append(Inconsistencia(
                        campo="quantidade", severidade="alta", documentos=docs,
                        descricao=f"“{ia.descricao}”: {ia.quantidade:g} {ia.unidade or ''} em {a.tipo_documento} "
                                  f"× {ib.quantidade:g} {ib.unidade or ''} em {b.tipo_documento}."))

        if a.prazo_entrega_dias and b.prazo_entrega_dias and a.prazo_entrega_dias != b.prazo_entrega_dias:
            achados.append(Inconsistencia(
                campo="prazo de entrega", severidade="media", documentos=docs,
                descricao=f"{a.prazo_entrega_dias} dias em {a.tipo_documento} × "
                          f"{b.prazo_entrega_dias} dias em {b.tipo_documento}."))

        if a.valor_estimado and b.valor_estimado:
            diff = abs(a.valor_estimado - b.valor_estimado) / max(a.valor_estimado, b.valor_estimado)
            if diff > TOLERANCIA_VALOR:
                achados.append(Inconsistencia(
                    campo="valor estimado", severidade="alta", documentos=docs,
                    descricao=f"{brl(a.valor_estimado)} em {a.tipo_documento} × {brl(b.valor_estimado)} "
                              f"em {b.tipo_documento} ({diff:.1%} de diferença)."))

        ca, cb = _norm(a.criterio_julgamento), _norm(b.criterio_julgamento)
        if ca and cb and ca != cb and not (ca in cb or cb in ca):
            achados.append(Inconsistencia(
                campo="critério de julgamento", severidade="media", documentos=docs,
                descricao=f"“{a.criterio_julgamento}” × “{b.criterio_julgamento}”."))

        ma, mb = _norm(a.modalidade), _norm(b.modalidade)
        if ma and mb and ma.split()[0] != mb.split()[0]:
            achados.append(Inconsistencia(
                campo="modalidade", severidade="alta", documentos=docs,
                descricao=f"“{a.modalidade}” × “{b.modalidade}”."))
    return achados
