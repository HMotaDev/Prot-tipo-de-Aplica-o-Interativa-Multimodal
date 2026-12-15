"""Esquemas Pydantic das saídas do modelo.

A extração alimenta a análise de inconsistências (etapa seguinte), por isso
é validada: se o modelo devolver algo fora do formato, a aplicação avisa em vez
de seguir com dados quebrados.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

TipoDocumento = Literal["ETP", "TR", "EDITAL", "CONTRATO", "OUTRO"]


class ItemQuantitativo(BaseModel):
    descricao: str = Field(description="Descrição curta do item, como aparece no documento")
    quantidade: float | None = Field(None, description="Quantidade numérica; null se não constar")
    unidade: str | None = Field(None, description="Unidade de medida (unidade, mês, kit...)")


class ExtracaoDocumento(BaseModel):
    tipo_documento: TipoDocumento
    orgao: str | None = Field(None, description="Órgão ou entidade responsável")
    objeto: str | None = Field(None, description="Objeto da contratação, em uma frase")
    modalidade: str | None = Field(None, description="Modalidade ou forma de contratação (ex.: pregão eletrônico, dispensa)")
    criterio_julgamento: str | None = Field(None, description="Critério de julgamento (ex.: menor preço por item)")
    valor_estimado: float | None = Field(None, description="Valor total estimado em reais, número sem símbolo")
    prazo_entrega_dias: int | None = Field(None, description="Prazo de entrega/execução em dias corridos")
    vigencia_meses: int | None = Field(None, description="Vigência contratual em meses, se houver")
    quantitativos: list[ItemQuantitativo] = Field(default_factory=list)
    fundamentos_legais: list[str] = Field(default_factory=list, description="Artigos citados, ex.: 'Lei 14.133/2021, art. 28, I'")
    campos_nao_encontrados: list[str] = Field(default_factory=list, description="Campos que o documento não informa")
    confianca: float = Field(ge=0, le=1, description="Confiança geral na extração, de 0 a 1")
    observacoes: str | None = Field(None, description="Ressalvas: trechos ilegíveis, ambiguidades")

    @field_validator("valor_estimado")
    @classmethod
    def valor_nao_negativo(cls, v):
        if v is not None and v < 0:
            raise ValueError("valor_estimado não pode ser negativo")
        return v


class Transcricao(BaseModel):
    texto: str = Field(description="Texto integral do documento, na ordem de leitura")
    legivel: bool = Field(description="false se a imagem estiver ilegível ou não for um documento")
    observacoes: str | None = None


class RespostaAssistente(BaseModel):
    resposta: str = Field(description="Resposta em português, objetiva")
    encontrou_resposta: bool = Field(description="false se o contexto não tem a informação")
    fontes: list[str] = Field(default_factory=list, description="Identificadores [n] dos trechos usados")


class Inconsistencia(BaseModel):
    campo: str
    severidade: Literal["alta", "media", "baixa"]
    descricao: str
    documentos: list[str]
