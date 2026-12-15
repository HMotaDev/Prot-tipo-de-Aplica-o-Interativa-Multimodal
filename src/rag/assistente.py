"""Perguntas e respostas sobre o processo (RAG) com memória de janela deslizante.

Contexto enviado ao modelo a cada pergunta:
1. Resumo fixo dos campos extraídos dos documentos (curto, sempre presente).
2. Os k trechos mais relevantes (documentos do processo + base legal).
3. As últimas N trocas da conversa (janela deslizante).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src import config, prompts
from src.analise import seguranca
from src.llm.cliente import ClienteGemini
from src.rag import chunking
from src.rag.chunking import Trecho
from src.rag.indice import Indice
from src.schemas import ExtracaoDocumento, RespostaAssistente

JANELA_TROCAS = 4  # 4 perguntas + 4 respostas; ver justificativa no README


@dataclass
class Memoria:
    """Janela deslizante: guarda só as últimas JANELA_TROCAS trocas."""

    trocas: list[tuple[str, str]] = field(default_factory=list)

    def adicionar(self, pergunta: str, resposta: str) -> None:
        self.trocas.append((pergunta, resposta))
        self.trocas = self.trocas[-JANELA_TROCAS:]

    def como_texto(self) -> str:
        if not self.trocas:
            return "(início da conversa)"
        return "\n".join(f"Usuário: {p}\nAssistente: {r}" for p, r in self.trocas)


@dataclass
class RespostaComFontes:
    resposta: RespostaAssistente
    trechos: list[tuple[Trecho, float]]

    def fontes_citadas(self) -> list[tuple[Trecho, float]]:
        ids = {f.strip("[] ") for f in self.resposta.fontes}
        citados = [(t, s) for i, (t, s) in enumerate(self.trechos, 1) if str(i) in ids]
        return citados or self.trechos[:1]


def base_legal() -> list[Trecho]:
    trechos = []
    for arq in sorted(config.PASTA_BASE_LEGAL.glob("*.md")):
        trechos.extend(chunking.por_artigos(arq))
    return trechos


def montar_indice(documentos: dict[str, str], cliente: ClienteGemini | None, modo: str = "embeddings") -> Indice:
    """documentos: nome do arquivo -> texto (PyMuPDF ou transcrição)."""
    trechos = base_legal()
    for nome, texto in documentos.items():
        trechos.extend(chunking.por_paragrafos(nome, texto))
    return Indice(trechos, modo=modo, cliente=cliente)


def resumo_extracoes(extracoes: dict[str, ExtracaoDocumento]) -> str:
    if not extracoes:
        return "(nenhum documento analisado)"
    linhas = []
    for nome, e in extracoes.items():
        itens = "; ".join(f"{i.descricao}: {i.quantidade:g} {i.unidade or ''}".strip()
                          for i in e.quantitativos if i.quantidade is not None)
        linhas.append(f"- {nome} ({e.tipo_documento}): objeto={e.objeto}; modalidade={e.modalidade}; "
                      f"critério={e.criterio_julgamento}; valor={e.valor_estimado}; prazo_dias={e.prazo_entrega_dias}; "
                      f"itens={itens or 'não informado'}")
    return "\n".join(linhas)


def responder(pergunta: str, indice: Indice, cliente: ClienteGemini, memoria: Memoria,
              extracoes: dict[str, ExtracaoDocumento] | None = None, k: int = 4,
              versao_prompt: str | None = None) -> RespostaComFontes:
    trechos = indice.buscar(pergunta, k=k)
    contexto = "\n\n".join(f"[{i}] ({t.titulo})\n{seguranca.delimitar(t.fonte, t.texto)}"
                           for i, (t, _) in enumerate(trechos, 1))
    prompt_id, instrucao = prompts.carregar("assistente", versao_prompt)
    mensagem = (
        f"## Campos já extraídos dos documentos\n{resumo_extracoes(extracoes or {})}\n\n"
        f"## Trechos recuperados\n{contexto or '(nenhum trecho)'}\n\n"
        f"## Conversa recente\n{memoria.como_texto()}\n\n"
        f"## Pergunta atual\n{pergunta}"
    )
    resposta = cliente.gerar("pergunta", prompt_id, instrucao, [mensagem], esquema=RespostaAssistente, temperatura=0.2)
    memoria.adicionar(pergunta, resposta.resposta)
    return RespostaComFontes(resposta=resposta, trechos=trechos)
