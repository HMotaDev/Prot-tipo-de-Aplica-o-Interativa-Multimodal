"""Cliente do Gemini com retentativa, saída estruturada e registro de custo.

Toda chamada ao modelo passa por aqui: assim nenhuma etapa esquece de
registrar tokens/latência/custo nem de tratar erros da API.
"""
from __future__ import annotations

import json
import random
import time
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError

from src import config
from src.llm import erros
from src.monitoring import uso

T = TypeVar("T", bound=BaseModel)

RECUPERAVEIS = {429, 500, 502, 503, 504}

# Na avaliação real, rajadas de 503 esgotaram 3 tentativas (2 s + 4 s de espera) e uma
# chamada sem tempo limite ficou presa por 17 min. Daí: 5 tentativas e 120 s por chamada.
TEMPO_LIMITE_S = 120


class ClienteGemini:
    def __init__(self, modelo: str | None = None, chave: str | None = None,
                 max_tentativas: int = 5, espera_base_s: float = 2.0,
                 arquivo_uso=None, _sdk_client: Any = None,
                 _dormir: Callable[[float], None] = time.sleep):
        self.modelo = modelo or config.modelo_configurado()
        self.max_tentativas = max_tentativas
        self.espera_base_s = espera_base_s
        self.arquivo_uso = arquivo_uso
        self._dormir = _dormir
        if _sdk_client is not None:  # usado nos testes, sem rede
            self._sdk = _sdk_client
        else:
            chave = chave or config.ler_chave()
            if not chave:
                raise erros.chave_ausente()
            from google import genai
            from google.genai import types

            # Tempo limite em milissegundos; ao estourar, a falha é tratada como sem_conexao e repetida.
            self._sdk = genai.Client(api_key=chave,
                                     http_options=types.HttpOptions(timeout=TEMPO_LIMITE_S * 1000))

    # ------------------------------------------------------------------ geração
    def gerar(self, etapa: str, prompt_id: str, instrucao_sistema: str,
              partes: list[Any], esquema: type[T] | None = None,
              temperatura: float = 0.1) -> T | str:
        """Chama o modelo. Com `esquema`, devolve um objeto Pydantic validado."""
        from google.genai import types

        cfg: dict[str, Any] = {"system_instruction": instrucao_sistema, "temperature": temperatura}
        if esquema is not None:
            cfg["response_mime_type"] = "application/json"
            cfg["response_json_schema"] = esquema.model_json_schema()

        resposta, registro = self._com_retentativa(
            etapa, prompt_id,
            lambda: self._sdk.models.generate_content(
                model=self.modelo, contents=partes, config=types.GenerateContentConfig(**cfg)),
        )
        texto = (getattr(resposta, "text", None) or "").strip()
        if esquema is None:
            uso.registrar(registro, self.arquivo_uso)
            return texto
        try:
            objeto = esquema.model_validate(json.loads(texto))
        except (json.JSONDecodeError, ValidationError) as e:
            registro.status = "saida_invalida"
            uso.registrar(registro, self.arquivo_uso)
            raise erros.saida_invalida(str(e)) from e
        uso.registrar(registro, self.arquivo_uso)
        return objeto

    # -------------------------------------------------------------- embeddings
    def embeddings(self, textos: list[str], tarefa: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
        from google.genai import types

        vetores: list[list[float]] = []
        for i in range(0, len(textos), 100):  # limite de itens por requisição
            lote = textos[i:i + 100]
            resposta, registro = self._com_retentativa(
                "embeddings", tarefa,
                lambda lote=lote: self._sdk.models.embed_content(
                    model=config.MODELO_EMBEDDINGS, contents=lote,
                    config=types.EmbedContentConfig(task_type=tarefa)),
                modelo_registro=config.MODELO_EMBEDDINGS,
            )
            # A API de embeddings não devolve contagem de tokens: estimamos ~4 caracteres por token.
            registro.tokens_entrada = sum(len(t) for t in lote) // 4
            registro.custo_usd = config.custo_usd(config.MODELO_EMBEDDINGS, registro.tokens_entrada, 0)
            uso.registrar(registro, self.arquivo_uso)
            vetores.extend(e.values for e in resposta.embeddings)
        return vetores

    # ------------------------------------------------------------- retentativa
    def _com_retentativa(self, etapa: str, prompt_id: str, chamada: Callable[[], Any],
                         modelo_registro: str | None = None):
        modelo = modelo_registro or self.modelo
        inicio = time.perf_counter()
        ultimo_erro: erros.ErroAplicacao | None = None
        for tentativa in range(1, self.max_tentativas + 1):
            try:
                resposta = chamada()
            except Exception as e:  # noqa: BLE001 - traduzimos qualquer falha do SDK
                ultimo_erro = self._traduzir(e)
                status = getattr(e, "code", None)
                if (status in RECUPERAVEIS or ultimo_erro.codigo == "sem_conexao") and tentativa < self.max_tentativas:
                    # Backoff exponencial com jitter: 2, 4, 8, 16 s (+ até 1 s aleatório).
                    self._dormir(self.espera_base_s * 2 ** (tentativa - 1) + random.random())
                    continue
                uso.registrar(uso.RegistroUso(
                    etapa=etapa, modelo=modelo, prompt=prompt_id,
                    latencia_s=time.perf_counter() - inicio, tentativas=tentativa,
                    status=ultimo_erro.codigo), self.arquivo_uso)
                raise ultimo_erro from e
            latencia = time.perf_counter() - inicio
            meta = getattr(resposta, "usage_metadata", None)
            entrada = int(getattr(meta, "prompt_token_count", 0) or 0)
            saida = int(getattr(meta, "candidates_token_count", 0) or 0)
            raciocinio = int(getattr(meta, "thoughts_token_count", 0) or 0)
            registro = uso.RegistroUso(
                etapa=etapa, modelo=modelo, prompt=prompt_id,
                tokens_entrada=entrada, tokens_saida=saida, tokens_raciocinio=raciocinio,
                latencia_s=latencia, custo_usd=config.custo_usd(modelo, entrada, saida + raciocinio),
                tentativas=tentativa,
            )
            return resposta, registro
        raise ultimo_erro or erros.sem_conexao()  # pragma: no cover

    @staticmethod
    def _traduzir(e: Exception) -> erros.ErroAplicacao:
        status = getattr(e, "code", None)
        if isinstance(status, int):
            return erros.de_status_http(status, str(getattr(e, "message", "") or e))
        nome = type(e).__name__.lower()
        if any(p in nome for p in ("timeout", "connect", "network")) or isinstance(e, (ConnectionError, TimeoutError)):
            return erros.sem_conexao()
        return erros.ErroAplicacao("erro_api", "Ocorreu um erro inesperado ao chamar o Gemini.", str(e)[:200])
