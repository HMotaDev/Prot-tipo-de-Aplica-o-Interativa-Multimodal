"""Etapas multimodais: transcrição (imagem/PDF escaneado) e extração estruturada."""
from __future__ import annotations

from dataclasses import dataclass, field

from google.genai import types

from src import config, prompts
from src.analise import seguranca
from src.llm.cliente import ClienteGemini
from src.llm.erros import ErroAplicacao
from src.multimodal.documentos import Documento
from src.schemas import ExtracaoDocumento, Transcricao

CAMPOS_ESSENCIAIS = ["objeto", "valor_estimado", "quantitativos"]


@dataclass
class ResultadoDocumento:
    documento: Documento
    extracao: ExtracaoDocumento
    alertas_injecao: list[str] = field(default_factory=list)
    motivos_revisao: list[str] = field(default_factory=list)

    @property
    def precisa_revisao(self) -> bool:
        return bool(self.motivos_revisao)


def transcrever(doc: Documento, cliente: ClienteGemini) -> Documento:
    """Preenche doc.texto usando o Gemini quando não há camada de texto (imagem ou escaneado)."""
    if not doc.precisa_transcricao:
        return doc
    prompt_id, instrucao = prompts.carregar("transcricao")
    t = cliente.gerar(
        "transcricao", prompt_id, instrucao,
        [types.Part.from_bytes(data=doc.dados, mime_type=doc.mime),
         f"Transcreva o documento “{doc.nome}”."],
        esquema=Transcricao,
    )
    if not t.legivel or len(t.texto.strip()) < 40:
        raise ErroAplicacao("arquivo_ilegivel",
                            f"O Gemini não conseguiu ler o conteúdo de “{doc.nome}”.",
                            t.observacoes or "Envie uma digitalização mais nítida, sem cortes ou reflexos.")
    doc.texto = t.texto
    return doc


def extrair(doc: Documento, cliente: ClienteGemini, versao_prompt: str | None = None) -> ResultadoDocumento:
    """Extrai os campos do processo a partir do arquivo original (multimodal) + texto."""
    prompt_id, instrucao = prompts.carregar("extracao", versao_prompt)
    partes: list = [types.Part.from_bytes(data=doc.dados, mime_type=doc.mime)]
    if doc.texto.strip():
        partes.append("Texto extraído do mesmo arquivo, para apoio:\n" + seguranca.delimitar(doc.nome, doc.texto[:30000]))
    partes.append(f"Extraia os campos do documento “{doc.nome}”.")
    extracao = cliente.gerar("extracao", prompt_id, instrucao, partes, esquema=ExtracaoDocumento)

    resultado = ResultadoDocumento(documento=doc, extracao=extracao,
                                   alertas_injecao=seguranca.detectar_injecao(doc.texto))
    resultado.motivos_revisao = motivos_revisao(resultado)
    return resultado


def motivos_revisao(r: ResultadoDocumento) -> list[str]:
    """Regras que mandam o caso para conferência humana."""
    motivos = []
    if r.extracao.confianca < config.LIMIAR_CONFIANCA:
        motivos.append(f"confiança baixa ({r.extracao.confianca:.0%})")
    faltando = [c for c in CAMPOS_ESSENCIAIS if not getattr(r.extracao, c)]
    if faltando:
        motivos.append("campos essenciais ausentes: " + ", ".join(faltando))
    if r.alertas_injecao:
        motivos.append("o documento contém texto que tenta dar instruções ao sistema")
    return motivos
