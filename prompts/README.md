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

> **O que a medição mostrou (15/12/2026):** os motivos da v2 eram hipóteses da
> revisão manual, feita com o gemini-2.5-flash, que depois ficou indisponível para
> chaves novas. Com os modelos usados de fato (gemini-3.1-flash-lite e
> gemini-3.5-flash-lite), a **v1 já acertou 12/12** na extração, sem misturar
> prazo com vigência nem valor unitário com total. A v2 também acertou 12/12.
> Neste conjunto de teste, portanto, a v2 **não trouxe ganho medível de acerto**.
> Ela continua como padrão pelas regras explícitas de segurança (injeção) e de
> `confianca`, que a v1 não tem, ao custo de cerca de 490 tokens de entrada a mais
> por extração (média de 1.097 com a v1 contra 1.584 com a v2), cerca de
> US$ 0,00012 por extração no gemini-3.1-flash-lite. Não foi criada uma v3, porque nenhuma falha de extração veio do
> prompt. Resultados em `avaliacao/resultados/` e no README.
