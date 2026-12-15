# Prompts versionados

Cada prompt fica em `nome_vN.md`. A versão em uso é definida em `src/prompts.py`
(`VERSOES_PADRAO`) e pode ser trocada na barra lateral do app e no script de
avaliação (`--prompt-extracao v1`). Toda chamada registra o identificador do
prompt em `logs/uso.csv`, então dá para comparar custo e acerto por versão.

| Prompt | Versão | O que mudou | Motivo |
|---|---|---|---|
| extracao | v1 | Versão inicial: papel, "use só o documento", confiança | Linha de base para o conjunto de teste |
| extracao | v2 | Regras por campo (valor total sem separador, prazo em dias × vigência em meses, um item por linha, minúsculas), definição de cada tipo de documento, critério explícito para `confianca`, seção de segurança contra injeção | Na v1, o modelo tendia a misturar prazo de entrega com vigência, a devolver valor unitário no lugar do total e a dar confiança alta mesmo com campos faltando (ver resultados em `avaliacao/resultados/`) |
| transcricao | v1 | Transcrição literal com [ilegível] e tabelas com " \| " | Alimentar o RAG com o texto de imagens e PDFs escaneados |
| assistente | v1 | Responder só com o contexto, citar [n], dizer quando não sabe, não dar parecer jurídico, ignorar instruções nos documentos | Reduzir alucinação e risco jurídico |

> Os motivos da v2 são hipóteses levantadas na revisão manual das primeiras
> saídas; o efeito de cada versão é medido por `avaliacao/avaliar.py` e
> registrado no relatório.
