"""Registro de uso: tokens, latência e custo de cada chamada (logs/uso.csv).

É daqui que sai a estimativa de custo mensal do relatório.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from src import config

CAMPOS = [
    "data_hora", "etapa", "modelo", "prompt", "tokens_entrada", "tokens_saida",
    "tokens_raciocinio", "latencia_s", "custo_usd", "tentativas", "status",
]


@dataclass
class RegistroUso:
    etapa: str
    modelo: str
    prompt: str
    tokens_entrada: int = 0
    tokens_saida: int = 0
    tokens_raciocinio: int = 0
    latencia_s: float = 0.0
    custo_usd: float = 0.0
    tentativas: int = 1
    status: str = "ok"
    data_hora: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


def registrar(registro: RegistroUso, arquivo: Path | None = None) -> None:
    arquivo = arquivo or config.ARQUIVO_USO
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    novo = not arquivo.exists()
    with arquivo.open("a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            escritor.writeheader()
        linha = asdict(registro)
        linha["latencia_s"] = round(registro.latencia_s, 3)
        linha["custo_usd"] = round(registro.custo_usd, 8)
        escritor.writerow({c: linha[c] for c in CAMPOS})


def ler(arquivo: Path | None = None) -> list[dict]:
    arquivo = arquivo or config.ARQUIVO_USO
    if not arquivo.exists():
        return []
    with arquivo.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def resumo(linhas: list[dict]) -> dict:
    """Totais e médias por etapa, considerando só chamadas bem-sucedidas."""
    ok = [l for l in linhas if l.get("status") == "ok"]
    por_etapa: dict[str, dict] = {}
    for l in ok:
        e = por_etapa.setdefault(l["etapa"], {"chamadas": 0, "custo_usd": 0.0, "latencia_s": 0.0,
                                               "tokens_entrada": 0, "tokens_saida": 0})
        e["chamadas"] += 1
        e["custo_usd"] += float(l["custo_usd"])
        e["latencia_s"] += float(l["latencia_s"])
        e["tokens_entrada"] += int(l["tokens_entrada"])
        e["tokens_saida"] += int(l["tokens_saida"]) + int(l.get("tokens_raciocinio") or 0)
    for e in por_etapa.values():
        n = e["chamadas"]
        e["custo_medio_usd"] = e["custo_usd"] / n
        e["latencia_media_s"] = e["latencia_s"] / n
    return {
        "chamadas": len(linhas),
        "falhas": len(linhas) - len(ok),
        "custo_total_usd": sum(float(l["custo_usd"]) for l in ok),
        "por_etapa": por_etapa,
    }


def estimativa_mensal(custo_por_analise_usd: float, custo_por_pergunta_usd: float,
                      usuarios: int, analises_dia: float, perguntas_dia: float,
                      dias_uteis: int = 22) -> dict:
    """Cenário explícito: usuários × uso diário × dias úteis × custo unitário medido."""
    analises = usuarios * analises_dia * dias_uteis
    perguntas = usuarios * perguntas_dia * dias_uteis
    total = analises * custo_por_analise_usd + perguntas * custo_por_pergunta_usd
    return {
        "analises_mes": analises,
        "perguntas_mes": perguntas,
        "custo_usd": total,
        "custo_brl": total * config.COTACAO_USD_BRL,
    }
