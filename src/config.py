"""Configuração central: caminhos, variáveis de ambiente e tabela de preços.

A chave da API é lida SOMENTE de variáveis de ambiente (.env local ou Secrets
da plataforma de publicação). Nunca é gravada em código, log ou tela.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
PASTA_PROMPTS = RAIZ / "prompts"
PASTA_DADOS = RAIZ / "dados"
PASTA_EXEMPLOS = PASTA_DADOS / "exemplos"
PASTA_BASE_LEGAL = PASTA_DADOS / "base_legal"
PASTA_INDICE = PASTA_DADOS / "indice"
PASTA_LOGS = RAIZ / "logs"
ARQUIVO_USO = PASTA_LOGS / "uso.csv"

load_dotenv(RAIZ / ".env")


@dataclass(frozen=True)
class PrecoModelo:
    """Preço em US$ por 1 milhão de tokens (plano pago, tarifa padrão)."""

    entrada: float
    saida: float  # inclui tokens de raciocínio ("thinking")


# Fonte: https://ai.google.dev/gemini-api/docs/pricing (consultado em 15/12/2026).
# Os preços mudam: confira antes de usar a estimativa em decisões reais.
PRECOS: dict[str, PrecoModelo] = {
    "gemini-2.5-flash": PrecoModelo(entrada=0.30, saida=2.50),
    "gemini-3.1-flash-lite": PrecoModelo(entrada=0.25, saida=1.50),
    "gemini-2.5-flash-lite": PrecoModelo(entrada=0.10, saida=0.40),
    "gemini-3.5-flash": PrecoModelo(entrada=1.50, saida=9.00),
    "gemini-embedding-001": PrecoModelo(entrada=0.15, saida=0.0),
}

MODELO_PADRAO = "gemini-2.5-flash"
MODELO_ALTERNATIVO = "gemini-3.1-flash-lite"
MODELO_EMBEDDINGS = "gemini-embedding-001"

# Cotação usada só para exibir valores em reais na interface e no relatório.
COTACAO_USD_BRL = float(os.getenv("COTACAO_USD_BRL", "5.50"))

# Limites de entrada (evitam custo e latência descontrolados).
TAMANHO_MAXIMO_MB = 15
PAGINAS_MAXIMAS = 40
TIPOS_ACEITOS = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# Revisão humana: abaixo desta confiança, o documento é marcado para conferência.
LIMIAR_CONFIANCA = 0.7


def ler_chave() -> str | None:
    """Retorna a chave do Gemini, ou None se não estiver configurada."""
    chave = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if chave and chave.strip() and not chave.startswith("sua-chave"):
        return chave.strip()
    return None


def modelo_configurado() -> str:
    return os.getenv("GEMINI_MODELO", MODELO_PADRAO)


def custo_usd(modelo: str, tokens_entrada: int, tokens_saida: int) -> float:
    """Custo estimado de uma chamada. Modelo sem preço conhecido custa 0 e é sinalizado no log."""
    preco = PRECOS.get(modelo)
    if preco is None:
        return 0.0
    return (tokens_entrada * preco.entrada + tokens_saida * preco.saida) / 1_000_000
