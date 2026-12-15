"""Mede o acerto@k da recuperação (RAG) nas perguntas do conjunto de teste.

    python avaliacao/avaliar_rag.py --busca lexical      # sem custo, sem chave
    python avaliacao/avaliar_rag.py --busca embeddings   # usa a API do Gemini

O texto dos documentos do processo vem do PyMuPDF (PDFs com camada de texto),
então este script não chama o LLM de geração.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from avaliacao.criterios import fonte_no_topo  # noqa: E402
from src import config  # noqa: E402
from src.multimodal import documentos  # noqa: E402
from src.rag import assistente  # noqa: E402

KS = (1, 3, 5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--busca", choices=["lexical", "embeddings"], default="lexical")
    args = ap.parse_args()

    casos = json.loads((RAIZ / "avaliacao" / "casos_teste.json").read_text(encoding="utf-8"))["perguntas"]
    casos = [c for c in casos if c.get("fonte")]
    textos = {}
    for arq in sorted(config.PASTA_EXEMPLOS.glob("*.pdf")):
        textos[arq.name] = documentos.carregar(arq.name, arq.read_bytes()).texto

    cliente = None
    if args.busca == "embeddings":
        from src.llm.cliente import ClienteGemini
        cliente = ClienteGemini()
    indice = assistente.montar_indice(textos, cliente, modo=args.busca)

    linhas, acertos = [], {k: 0 for k in KS}
    for c in casos:
        trechos = [t for t, _ in indice.buscar(c["pergunta"], k=max(KS))]
        pos = fonte_no_topo(c, trechos)
        for k in KS:
            acertos[k] += int(pos is not None and pos <= k)
        linhas.append({"id": c["id"], "pergunta": c["pergunta"], "fonte_esperada": c["fonte"],
                       "posicao": pos, "top1": trechos[0].titulo})
        print(f"{c['id']}  posição={pos!s:>4}  top1={trechos[0].titulo}")

    n = len(casos)
    resumo = {f"acerto@{k}": round(acertos[k] / n, 3) for k in KS}
    print(f"\nBusca {args.busca} | {n} perguntas | " + " | ".join(f"{k}: {v:.0%}" for k, v in resumo.items()))
    saida = RAIZ / "avaliacao" / "resultados" / f"rag_{args.busca}_{datetime.now():%Y%m%d_%H%M%S}.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps({"busca": args.busca, "trechos_indexados": len(indice.trechos),
                                 "resumo": resumo, "casos": linhas}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Resultado salvo em", saida.relative_to(RAIZ))


if __name__ == "__main__":
    main()
