"""Erros com mensagem pronta para o usuário final.

A interface nunca mostra stack trace: mostra `mensagem` e, se houver, `dica`.
"""
from __future__ import annotations


class ErroAplicacao(Exception):
    def __init__(self, codigo: str, mensagem: str, dica: str = "", recuperavel: bool = False):
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem
        self.dica = dica
        self.recuperavel = recuperavel


def chave_ausente() -> ErroAplicacao:
    return ErroAplicacao(
        "chave_ausente",
        "A chave da API do Gemini não está configurada.",
        "Copie .env.example para .env e preencha GEMINI_API_KEY (veja o README).",
    )


def de_status_http(status: int | None, detalhe: str = "") -> ErroAplicacao:
    """Traduz o código HTTP devolvido pela API em mensagem compreensível."""
    if status in (401, 403):
        return ErroAplicacao(
            "chave_invalida",
            "A chave da API foi recusada pelo Gemini (inválida, revogada ou sem permissão).",
            "Gere uma nova chave em aistudio.google.com e atualize o .env.",
        )
    if status == 429:
        return ErroAplicacao(
            "cota_esgotada",
            "O limite de uso da API foi atingido (cota ou requisições por minuto).",
            "Aguarde um minuto e tente de novo, ou troque para um modelo com cota disponível.",
            recuperavel=True,
        )
    if status == 400:
        return ErroAplicacao(
            "requisicao_invalida",
            "O Gemini não aceitou o conteúdo enviado.",
            "Verifique se o arquivo não está corrompido ou protegido por senha. " + detalhe[:200],
        )
    if status == 404:
        return ErroAplicacao(
            "modelo_inexistente",
            "O modelo escolhido não existe ou não está disponível para esta chave.",
            "Troque o modelo na barra lateral ou ajuste GEMINI_MODELO no .env. " + detalhe[:200],
        )
    if status is not None and status >= 500:
        return ErroAplicacao(
            "api_indisponivel",
            "O serviço do Gemini está instável ou fora do ar no momento.",
            "Tente novamente em alguns minutos.",
            recuperavel=True,
        )
    return ErroAplicacao("erro_api", "Ocorreu um erro inesperado ao chamar o Gemini.", detalhe[:200])


def sem_conexao() -> ErroAplicacao:
    return ErroAplicacao(
        "sem_conexao",
        "Não foi possível conectar ao Gemini (sem internet, proxy ou tempo esgotado).",
        "Verifique a conexão e tente novamente.",
        recuperavel=True,
    )


def saida_invalida(detalhe: str) -> ErroAplicacao:
    return ErroAplicacao(
        "saida_invalida",
        "O modelo respondeu, mas a resposta não seguiu o formato esperado.",
        "Tente novamente ou use outra versão de prompt. Detalhe: " + detalhe[:200],
    )
