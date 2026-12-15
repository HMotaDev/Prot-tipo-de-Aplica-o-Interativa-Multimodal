"""Carrega prompts versionados da pasta prompts/ (ex.: extracao_v2.md)."""
from __future__ import annotations

from functools import lru_cache

from src import config

VERSOES_PADRAO = {"extracao": "v2", "transcricao": "v1", "assistente": "v1"}


@lru_cache(maxsize=None)
def carregar(nome: str, versao: str | None = None) -> tuple[str, str]:
    """Devolve (identificador, texto). O identificador vai para o log de uso."""
    versao = versao or VERSOES_PADRAO[nome]
    caminho = config.PASTA_PROMPTS / f"{nome}_{versao}.md"
    if not caminho.exists():
        raise FileNotFoundError(f"Prompt não encontrado: {caminho.name}")
    return f"{nome}_{versao}", caminho.read_text(encoding="utf-8").strip()


def versoes_disponiveis(nome: str) -> list[str]:
    return sorted(p.stem.split("_")[-1] for p in config.PASTA_PROMPTS.glob(f"{nome}_v*.md"))
