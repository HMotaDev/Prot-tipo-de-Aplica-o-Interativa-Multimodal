"""Índice vetorial simples em memória (numpy), com dois modos de busca:

- "embeddings": vetores do gemini-embedding-001 + similaridade de cosseno.
- "lexical": TF-IDF local, sem custo e sem rede (usado como linha de base e
  como alternativa quando a API de embeddings falha).

Para poucas centenas de trechos, numpy resolve em milissegundos; um banco
vetorial (ChromaDB etc.) só adicionaria dependência e instalação.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter

import numpy as np

from src import config
from src.rag.chunking import Trecho

STOPWORDS = set("""
a o as os de da do das dos e em no na nos nas um uma uns umas para por com sem que se ao aos
qual quais como sobre ser é são foi pelo pela pelos pelas ou mais menos este esta esse essa isso
the of and lei art inciso
""".split())


def _tokens(texto: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return [p for p in re.findall(r"[a-z0-9]+", t) if p not in STOPWORDS and len(p) > 1]


class Indice:
    def __init__(self, trechos: list[Trecho], modo: str = "embeddings", cliente=None, usar_cache: bool = True):
        if modo not in ("embeddings", "lexical"):
            raise ValueError("modo deve ser 'embeddings' ou 'lexical'")
        self.trechos = trechos
        self.modo = modo
        self.cliente = cliente
        if not trechos:
            self.matriz = np.zeros((0, 1))
            return
        if modo == "embeddings":
            self.matriz = self._embeddings(usar_cache)
        else:
            self._montar_tfidf()

    # ------------------------------------------------------------ embeddings
    def _embeddings(self, usar_cache: bool) -> np.ndarray:
        textos = [t.texto for t in self.trechos]
        chave = hashlib.sha256(("\n§".join(textos) + config.MODELO_EMBEDDINGS).encode()).hexdigest()[:16]
        cache = config.PASTA_INDICE / f"emb_{chave}.npy"
        if usar_cache and cache.exists():
            return np.load(cache)
        if self.cliente is None:
            raise ValueError("modo 'embeddings' precisa de um cliente")
        matriz = self._normalizar(np.array(self.cliente.embeddings(textos, "RETRIEVAL_DOCUMENT"), dtype=np.float32))
        if usar_cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache, matriz)
        return matriz

    # ---------------------------------------------------------------- TF-IDF
    def _montar_tfidf(self) -> None:
        docs = [Counter(_tokens(t.texto)) for t in self.trechos]
        vocab = sorted({p for d in docs for p in d})
        self.vocab = {p: i for i, p in enumerate(vocab)}
        n = len(docs)
        df = Counter(p for d in docs for p in d)
        self.idf = np.array([math.log((1 + n) / (1 + df[p])) + 1 for p in vocab], dtype=np.float32)
        m = np.zeros((n, len(vocab)), dtype=np.float32)
        for i, d in enumerate(docs):
            for p, c in d.items():
                m[i, self.vocab[p]] = (1 + math.log(c)) * self.idf[self.vocab[p]]
        self.matriz = self._normalizar(m)

    def _vetor_lexical(self, consulta: str) -> np.ndarray:
        v = np.zeros(len(self.vocab), dtype=np.float32)
        for p, c in Counter(_tokens(consulta)).items():
            if p in self.vocab:
                v[self.vocab[p]] = (1 + math.log(c)) * self.idf[self.vocab[p]]
        return self._normalizar(v[None, :])[0]

    # ----------------------------------------------------------------- busca
    def buscar(self, consulta: str, k: int = 4) -> list[tuple[Trecho, float]]:
        if not self.trechos:
            return []
        if self.modo == "embeddings":
            v = self._normalizar(np.array(self.cliente.embeddings([consulta], "RETRIEVAL_QUERY"), dtype=np.float32))[0]
        else:
            v = self._vetor_lexical(consulta)
        notas = self.matriz @ v
        ordem = np.argsort(-notas)[:k]
        return [(self.trechos[i], float(notas[i])) for i in ordem]

    @staticmethod
    def _normalizar(m: np.ndarray) -> np.ndarray:
        normas = np.linalg.norm(m, axis=1, keepdims=True)
        normas[normas == 0] = 1
        return m / normas
