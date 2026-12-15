"""Avaliação automatizada de ponta a ponta (extração, inconsistências e perguntas).

Exemplos:
    python avaliacao/avaliar.py                                   # modelo e prompts padrão
    python avaliacao/avaliar.py --prompt-extracao v1              # compara versões de prompt
    python avaliacao/avaliar.py --modelo gemini-3.1-flash-lite    # compara modelos

Cada execução grava avaliacao/resultados/<data>_<modelo>_<prompt>.json com
acerto por caso, latência e custo (lidos do registro de uso desta execução).
Rode a cada mudança de prompt ou de modelo.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from avaliacao import criterios  # noqa: E402
from src import config  # noqa: E402
from src.analise import extracao, inconsistencias  # noqa: E402
from src.llm.cliente import ClienteGemini  # noqa: E402
from src.llm.erros import ErroAplicacao  # noqa: E402
from src.monitoring import uso  # noqa: E402
from src.multimodal import documentos  # noqa: E402
from src.rag import assistente  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default=config.modelo_configurado())
    ap.add_argument("--prompt-extracao", default=None, help="v1, v2...")
    ap.add_argument("--busca", choices=["lexical", "embeddings"], default="embeddings")
    ap.add_argument("--pausa", type=float, default=0.0, help="segundos entre chamadas (plano gratuito)")
    args = ap.parse_args()

    casos = json.loads((RAIZ / "avaliacao" / "casos_teste.json").read_text(encoding="utf-8"))
    rotulo = f"{datetime.now():%Y%m%d_%H%M%S}_{args.modelo}_{args.prompt_extracao or 'padrao'}"
    log = RAIZ / "avaliacao" / "resultados" / f"uso_{rotulo}.csv"
    cliente = ClienteGemini(modelo=args.modelo, arquivo_uso=log)
    resultados: dict[str, list] = {"extracao": [], "processo": [], "perguntas": []}

    # 1) Extração: cada arquivo é processado uma vez e reaproveitado pelos casos.
    cache: dict[str, extracao.ResultadoDocumento] = {}
    textos: dict[str, str] = {}

    def processar(nome: str):
        if nome not in cache:
            caminho = config.PASTA_EXEMPLOS / nome
            doc = documentos.carregar(nome, caminho.read_bytes())
            doc = extracao.transcrever(doc, cliente)
            cache[nome] = extracao.extrair(doc, cliente, args.prompt_extracao)
            textos[nome] = doc.texto
            time.sleep(args.pausa)
        return cache[nome]

    for c in casos["extracao"]:
        try:
            ok, obtido = criterios.acerto_extracao(c, processar(c["arquivo"]).extracao)
        except ErroAplicacao as e:
            ok, obtido = False, f"ERRO {e.codigo}: {e.mensagem}"
        resultados["extracao"].append({"id": c["id"], "ok": ok, "esperado": c["esperado"], "obtido": obtido})
        print(f"{c['id']} {'✔' if ok else '✘'}  {c['campo']}: esperado={c['esperado']} obtido={obtido}")

    # 2) Inconsistências (comparação determinística sobre as extrações).
    for c in casos["processo"]:
        try:
            achados = inconsistencias.comparar({n: processar(n).extracao for n in c["arquivos"]})
            campos = {a.campo for a in achados}
            ok = set(c["esperado"]) <= campos
            obtido = [a.descricao for a in achados]
        except ErroAplicacao as e:
            ok, obtido = False, f"ERRO {e.codigo}"
        resultados["processo"].append({"id": c["id"], "ok": ok, "esperado": c["esperado"], "obtido": obtido})
        print(f"{c['id']} {'✔' if ok else '✘'}  inconsistências: {obtido}")

    # 3) Perguntas com RAG (base legal + documentos do processo).
    for nome in [p.name for p in config.PASTA_EXEMPLOS.glob("*.pdf")]:
        processar(nome)
    indice = assistente.montar_indice(textos, cliente, modo=args.busca)
    extracoes = {n: r.extracao for n, r in cache.items()}
    for c in casos["perguntas"]:
        memoria = assistente.Memoria()  # cada pergunta é independente no teste
        try:
            r = assistente.responder(c["pergunta"], indice, cliente, memoria, extracoes)
            ok = criterios.acerto_pergunta(c, r.resposta)
            pos = criterios.fonte_no_topo(c, [t for t, _ in r.trechos]) if c.get("fonte") else None
            obtido = r.resposta.resposta
        except ErroAplicacao as e:
            ok, pos, obtido = False, None, f"ERRO {e.codigo}: {e.mensagem}"
        resultados["perguntas"].append({"id": c["id"], "ok": ok, "posicao_fonte": pos, "obtido": obtido})
        print(f"{c['id']} {'✔' if ok else '✘'}  {obtido[:110]}")
        time.sleep(args.pausa)

    # 4) Resumo com custo e latência medidos nesta execução.
    linhas = uso.ler(log)
    r_uso = uso.resumo(linhas)
    total_casos = sum(len(v) for v in resultados.values())
    total_ok = sum(x["ok"] for v in resultados.values() for x in v)
    resumo = {
        "modelo": args.modelo, "prompt_extracao": args.prompt_extracao or "padrao", "busca": args.busca,
        "acerto_total": f"{total_ok}/{total_casos}",
        **{f"acerto_{k}": f"{sum(x['ok'] for x in v)}/{len(v)}" for k, v in resultados.items()},
        "custo_total_usd": round(r_uso["custo_total_usd"], 6),
        "chamadas": r_uso["chamadas"], "falhas_api": r_uso["falhas"],
        "por_etapa": {k: {"custo_medio_usd": round(v["custo_medio_usd"], 6),
                          "latencia_media_s": round(v["latencia_media_s"], 2), "chamadas": v["chamadas"]}
                      for k, v in r_uso["por_etapa"].items()},
    }
    saida = RAIZ / "avaliacao" / "resultados" / f"{rotulo}.json"
    saida.write_text(json.dumps({"resumo": resumo, "casos": resultados}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps(resumo, ensure_ascii=False, indent=2))
    print("Resultado salvo em", saida.relative_to(RAIZ))


if __name__ == "__main__":
    main()
