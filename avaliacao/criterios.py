"""Critérios de acerto do conjunto de teste (usados por avaliar.py e pelos testes unitários)."""
from __future__ import annotations

import re
import unicodedata


def norm(texto) -> str:
    t = unicodedata.normalize("NFKD", str(texto).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def acerto_extracao(caso: dict, extracao) -> tuple[bool, str]:
    """Devolve (acertou, valor_obtido)."""
    valor = getattr(extracao, caso["campo"])
    criterio, esperado = caso["criterio"], caso["esperado"]
    if criterio == "igual":
        if isinstance(esperado, (int, float)):
            ok = valor is not None and abs(float(valor) - float(esperado)) < 0.01
        else:
            ok = norm(valor) == norm(esperado)
        return ok, str(valor)
    if criterio == "contem":
        return valor is not None and norm(esperado) in norm(valor), str(valor)
    if criterio == "item":
        palavra = norm(esperado["palavra"])
        itens = [i for i in valor if palavra in norm(i.descricao)]
        obtido = [i.quantidade for i in itens]
        return any(q == esperado["quantidade"] for q in obtido), str(obtido)
    raise ValueError(f"critério desconhecido: {criterio}")


def acerto_pergunta(caso: dict, resposta) -> bool:
    if caso.get("nao_sabe"):
        return resposta.encontrou_resposta is False
    return resposta.encontrou_resposta and norm(caso["contem"]) in norm(resposta.resposta)


def fonte_no_topo(caso: dict, trechos: list) -> int | None:
    """Posição (1-based) do primeiro trecho que corresponde à fonte esperada, ou None."""
    alvo = norm(caso["fonte"])
    for pos, t in enumerate(trechos, 1):
        if alvo in norm(t.titulo) or alvo in norm(t.fonte):
            return pos
    return None
